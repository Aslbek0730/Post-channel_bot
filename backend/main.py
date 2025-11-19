"""FastAPI entrypoint for the Post Channel Bot backend."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from typing import List

import anyio
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from logging.handlers import TimedRotatingFileHandler

from . import LOG_DIR
from .ai import AIServiceError, generate as generate_ai
from . import bot_api
from .db import (
    create_channel,
    create_post,
    delete_channel,
    fetch_history,
    fetch_stats,
    get_post,
    get_session,
    get_channels_for_broadcast,
    init_db,
    list_channels,
    log_publish_result,
    mark_post_status,
    set_channel_status,
)
from .schemas import (
    ChannelCreate,
    ChannelRead,
    GenerateRequest,
    GenerateResponse,
    HistoryResponse,
    PublishRequest,
    PublishResponse,
    PublishResult,
    StatsResponse,
)

load_dotenv()

ADMIN_ID = os.getenv("ADMIN_ID", "")
FRONTEND_ORIGIN = os.getenv("FRONTEND_ORIGIN", "*")
BOT_TOKEN = os.getenv("BOT_TOKEN", "")
RATE_LIMIT_SECONDS = 60

app = FastAPI(title="Post Channel Bot API", version="1.0.0")


def configure_logging() -> None:
    """Configure rotating file handler."""
    log_path = LOG_DIR / "backend.log"
    handler = TimedRotatingFileHandler(log_path, when="midnight", backupCount=7, encoding="utf-8")
    formatter = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
    handler.setFormatter(formatter)
    logging.basicConfig(level=logging.INFO, handlers=[handler, logging.StreamHandler()])


configure_logging()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[FRONTEND_ORIGIN] if FRONTEND_ORIGIN != "*" else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

if os.path.isdir("frontend"):
    app.mount("/frontend", StaticFiles(directory="frontend"), name="frontend")


# Rate limiting state for /api/generate
_rate_lock = asyncio.Lock()
_last_ai_call = 0.0


async def enforce_rate_limit() -> None:
    """Ensure AI is not called more than once per RATE_LIMIT_SECONDS."""
    global _last_ai_call  # noqa: PLW0603
    async with _rate_lock:
        now = time.monotonic()
        delta = now - _last_ai_call
        if delta < RATE_LIMIT_SECONDS:
            wait_for = RATE_LIMIT_SECONDS - delta
            await asyncio.sleep(wait_for)
        _last_ai_call = time.monotonic()


def require_admin(request: Request) -> None:
    """Check X-Admin-Id header against env ADMIN_ID."""
    header = request.headers.get("x-admin-id")
    if ADMIN_ID and header != ADMIN_ID:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": "Admin verification failed"},
        )


def require_bot_token(request: Request) -> None:
    header = request.headers.get("x-bot-token")
    if BOT_TOKEN and header != BOT_TOKEN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": "Bot token mismatch"},
        )


def db_dependency():
    with get_session() as session:
        yield session


@app.on_event("startup")
def on_startup() -> None:
    init_db()
    logging.getLogger(__name__).info("FastAPI started")


@app.post("/api/generate", response_model=GenerateResponse)
async def generate_endpoint(payload: GenerateRequest, session=Depends(db_dependency)) -> GenerateResponse:
    await enforce_rate_limit()
    try:
        text = await anyio.to_thread.run_sync(generate_ai, payload.category)
    except AIServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={"error": "AI service unavailable"},
        ) from exc
    post = create_post(session, text=text, category=payload.category, status="draft", language=payload.language)
    preview = f"{text[:120]}..." if len(text) > 120 else text
    return GenerateResponse(text=text, category=payload.category, preview=preview, post_id=post.id)


@app.post("/api/publish", response_model=PublishResponse)
async def publish_endpoint(
    payload: PublishRequest, request: Request, session=Depends(db_dependency)
) -> PublishResponse:
    require_admin(request)
    text = payload.text.strip()
    if not text:
        raise HTTPException(status_code=400, detail={"error": "Text cannot be empty"})

    if not payload.broadcast and not payload.channel_id:
        raise HTTPException(status_code=400, detail={"error": "channel_id is required when broadcast is false"})

    target_channels = get_channels_for_broadcast(
        session,
        channel_id=None if payload.broadcast else payload.channel_id,
    )
    if not target_channels:
        raise HTTPException(status_code=404, detail={"error": "No channels found"})

    post = get_post(session, payload.post_id) if payload.post_id else None
    if not post:
        post = create_post(session, text=text, category="manual", status="draft")
    else:
        post.text = text

    successes = 0
    errors: List[str] = []
    results: List[PublishResult] = []

    for channel in target_channels:
        ok, error = bot_api.publish_to_channel(channel.id, text)
        status_str = "sent" if ok else "failed"
        log_publish_result(
            session,
            post_id=post.id,
            channel_id=channel.id,
            status=status_str,
            error=error,
        )
        if ok:
            successes += 1
        else:
            errors.append(f"{channel.title}: {error}")
            results.append(PublishResult(channel_id=channel.id, status=status_str, error=error))
            if error and ("not enough rights" in error.lower() or "forbidden" in error.lower()):
                set_channel_status(session, channel.id, "blocked")
                bot_api.notify_admin(f"Channel {channel.title} blocked: {error}")
            continue
        results.append(PublishResult(channel_id=channel.id, status=status_str))

    if successes:
        mark_post_status(session, post.id, "published")
    else:
        mark_post_status(session, post.id, "draft")

    return PublishResponse(sent=successes, errors=errors, results=results)


@app.get("/api/channels", response_model=List[ChannelRead])
def channels_endpoint(session=Depends(db_dependency)):
    return list_channels(session)


@app.delete("/api/channels/{channel_id}")
def delete_channel_endpoint(channel_id: int, request: Request, session=Depends(db_dependency)):
    require_admin(request)
    deleted = delete_channel(session, channel_id)
    if not deleted:
        raise HTTPException(status_code=404, detail={"error": "Channel not found"})
    return {"status": "deleted", "channel_id": channel_id}


@app.post("/api/new-channel", status_code=201)
def new_channel_endpoint(payload: ChannelCreate, request: Request, session=Depends(db_dependency)):
    require_bot_token(request)
    channel = create_channel(
        session,
        channel_id=payload.id,
        title=payload.title,
        added_date_=payload.added_date,
    )
    return {"status": "ok", "channel_id": channel.id}


@app.get("/api/history", response_model=HistoryResponse)
def history_endpoint(session=Depends(db_dependency)):
    items = []
    for post, publish_records in fetch_history(session):
        items.append(
            {
                "id": post.id,
                "text": post.text,
                "category": post.category,
                "created_at": post.created_at,
                "status": post.status,
                "published_to": [
                    {
                        "channel_id": record.channel_id,
                        "status": record.status,
                        "error": record.error,
                        "sent_at": record.sent_at,
                    }
                    for record in publish_records
                ],
            }
        )
    return HistoryResponse(items=items)


@app.get("/api/stats", response_model=StatsResponse)
def stats_endpoint(session=Depends(db_dependency)):
    return StatsResponse(**fetch_stats(session))


@app.exception_handler(HTTPException)
async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
    detail = exc.detail if isinstance(exc.detail, dict) else {"error": exc.detail}
    return JSONResponse(status_code=exc.status_code, content=detail)

