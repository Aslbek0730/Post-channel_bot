"""Telegram bot entrypoint for Post Channel Bot."""

from __future__ import annotations

import logging
import os
from datetime import date
from typing import Optional

import httpx
from dotenv import load_dotenv
from telegram import Update
from telegram.constants import ParseMode
from telegram.ext import Application, ChatMemberHandler, CommandHandler, ContextTypes

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")

logging.basicConfig(level=logging.INFO, format="%(asctime)s [BOT] %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


async def _post_backend(path: str, payload: dict) -> Optional[dict]:
    url = f"{BACKEND_URL}{path}"
    headers = {"x-bot-token": BOT_TOKEN or ""}
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.post(url, json=payload, headers=headers)
        response.raise_for_status()
        return response.json()


async def _get_backend(path: str) -> Optional[dict]:
    url = f"{BACKEND_URL}{path}"
    async with httpx.AsyncClient(timeout=15.0) as client:
        response = await client.get(url)
        response.raise_for_status()
        return response.json()


async def send_admin_notification(context: ContextTypes.DEFAULT_TYPE, message: str) -> None:
    if ADMIN_ID:
        await context.bot.send_message(chat_id=ADMIN_ID, text=message, parse_mode=ParseMode.HTML)


async def handle_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    await update.effective_chat.send_message(
        "Salom! Bu bot Post Channel boshqaruv panelining yordamchisi. "
        "Generate va publish jarayonlari web interfeys orqali bajariladi.",
        parse_mode=ParseMode.HTML,
    )


async def handle_channels(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    try:
        data = await _get_backend("/api/channels")
    except Exception as exc:
        await update.effective_chat.send_message(f"Kanal ro'yxati olinmadi: {exc}")
        return
    text = "\n".join(f"{item['title']} ({item['id']})" for item in data) or "Hech qanday kanal yo'q"
    await update.effective_chat.send_message(text)


async def handle_generate(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    category = (context.args[0] if context.args else "news").lower()
    try:
        data = await _post_backend("/api/generate", {"category": category})
    except Exception as exc:
        await update.effective_chat.send_message(f"Generatsiya xatosi: {exc}")
        return
    await update.effective_chat.send_message(
        f"<b>{data['category'].title()}</b>\n{data['text']}",
        parse_mode=ParseMode.HTML,
    )


async def handle_chat_member(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    chat_member = update.my_chat_member or update.chat_member
    if not chat_member:
        return
    if chat_member.new_chat_member.user.id != context.bot.id:
        return
    status = chat_member.new_chat_member.status
    if status not in {"administrator", "member"}:
        return
    chat = chat_member.chat
    payload = {
        "id": chat.id,
        "title": chat.title or chat.username or "Channel",
        "added_date": date.today().isoformat(),
    }
    try:
        await _post_backend("/api/new-channel", payload)
        await send_admin_notification(context, f"Yangi kanal qo'shildi: {payload['title']}")
    except Exception as exc:
        logger.exception("Failed to notify backend about new channel: %s", exc)
        await send_admin_notification(context, f"Kanalni ro'yxatga qo'shib bo'lmadi: {exc}")


def build_application() -> Application:
    if not BOT_TOKEN:
        raise RuntimeError("BOT_TOKEN env is required.")
    return (
        Application.builder()
        .token(BOT_TOKEN)
        .build()
    )


def main() -> None:
    application = build_application()
    application.add_handler(CommandHandler("start", handle_start))
    application.add_handler(CommandHandler("channels", handle_channels))
    application.add_handler(CommandHandler("generate", handle_generate))
    application.add_handler(
        ChatMemberHandler(handle_chat_member, chat_member_types=("my_chat_member", "chat_member"))
    )
    application.run_polling(stop_signals=None)


if __name__ == "__main__":
    main()

