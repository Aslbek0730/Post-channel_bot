"""Database utilities and CRUD helpers for the Post Channel Bot backend."""

from __future__ import annotations

import logging
import os
from contextlib import contextmanager
from datetime import date, datetime
from typing import Iterable, List, Optional, Tuple

from dotenv import load_dotenv
from sqlalchemy import create_engine, func, select, update
from sqlalchemy.engine import Engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, scoped_session, sessionmaker

from .models import Base, Channel, Post, PostPublish

load_dotenv()
logger = logging.getLogger(__name__)

DEFAULT_DB_URL = "sqlite:///./channels.db"
DATABASE_URL = os.getenv("DATABASE_URL", DEFAULT_DB_URL)


def _build_engine() -> Engine:
    """Create a SQLAlchemy engine with SQLite specific kwargs when needed."""
    connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
    return create_engine(DATABASE_URL, echo=False, future=True, connect_args=connect_args)


engine = _build_engine()
SessionLocal = scoped_session(sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True))


def init_db() -> None:
    """Ensure all tables exist."""
    Base.metadata.create_all(bind=engine)
    logger.info("Database initialized at %s", DATABASE_URL)


@contextmanager
def get_session() -> Iterable[Session]:
    """Provide a transactional scope for DB operations."""
    session: Session = SessionLocal()
    try:
        yield session
        session.commit()
    except SQLAlchemyError as exc:
        session.rollback()
        logger.exception("Database error: %s", exc)
        raise
    finally:
        session.close()


def create_channel(session: Session, *, channel_id: int, title: str, added_date_: Optional[date] = None) -> Channel:
    """Insert or update a channel record."""
    added_date_ = added_date_ or date.today()
    channel = session.get(Channel, channel_id)
    if channel:
        channel.title = title
        channel.added_date = added_date_
        channel.status = "active"
    else:
        channel = Channel(id=channel_id, title=title, added_date=added_date_, status="active")
        session.add(channel)
    return channel


def set_channel_status(session: Session, channel_id: int, status: str) -> None:
    """Update the status field for a channel."""
    channel = session.get(Channel, channel_id)
    if channel:
        channel.status = status


def delete_channel(session: Session, channel_id: int) -> bool:
    """Remove channel from DB."""
    channel = session.get(Channel, channel_id)
    if not channel:
        return False
    session.delete(channel)
    return True


def list_channels(session: Session) -> List[Channel]:
    """Return all channels ordered by added_date DESC."""
    return session.execute(select(Channel).order_by(Channel.added_date.desc())).scalars().all()


def create_post(session: Session, *, text: str, category: str, status: str = "draft", language: str = "uz") -> Post:
    """Persist a newly generated post."""
    post = Post(text=text, category=category, status=status, language=language)
    session.add(post)
    session.flush()
    return post


def get_post(session: Session, post_id: int) -> Optional[Post]:
    """Fetch a post by ID."""
    return session.get(Post, post_id)


def mark_post_status(session: Session, post_id: int, status: str) -> None:
    """Update post status."""
    post = get_post(session, post_id)
    if post:
        post.status = status


def log_publish_result(
    session: Session,
    *,
    post_id: int,
    channel_id: int,
    status: str,
    error: Optional[str] = None,
    sent_at: Optional[datetime] = None,
) -> PostPublish:
    """Insert a PostPublish record."""
    record = PostPublish(
        post_id=post_id,
        channel_id=channel_id,
        status=status,
        error=error,
        sent_at=sent_at or datetime.utcnow(),
    )
    session.add(record)
    return record


def fetch_history(session: Session, limit: int = 50) -> List[Tuple[Post, List[PostPublish]]]:
    """Return recent posts with their publish records."""
    posts = (
        session.execute(select(Post).order_by(Post.created_at.desc()).limit(limit))
        .scalars()
        .all()
    )
    history = []
    for post in posts:
        history.append((post, list(post.publish_records)))
    return history


def fetch_stats(session: Session) -> dict:
    """Aggregate stats for dashboard."""
    total_posts = session.execute(select(func.count(Post.id))).scalar() or 0
    total_channels = session.execute(select(func.count(Channel.id))).scalar() or 0
    top_channels = (
        session.execute(
            select(Channel.title, func.count(PostPublish.id).label("sent"))
            .join(PostPublish, Channel.id == PostPublish.channel_id)
            .where(PostPublish.status == "sent")
            .group_by(Channel.id)
            .order_by(func.count(PostPublish.id).desc())
            .limit(5)
        )
        .all()
    )
    return {
        "posts": total_posts,
        "channels": total_channels,
        "top_channels": [{"title": title, "sent": sent} for title, sent in top_channels],
    }


def get_channels_for_broadcast(session: Session, *, channel_id: Optional[int] = None) -> List[Channel]:
    """Return one or many active channels for publishing."""
    query = select(Channel).where(Channel.status == "active")
    if channel_id:
        query = query.where(Channel.id == channel_id)
    return session.execute(query).scalars().all()


__all__ = [
    "engine",
    "SessionLocal",
    "init_db",
    "get_session",
    "create_channel",
    "list_channels",
    "create_post",
    "get_post",
    "mark_post_status",
    "log_publish_result",
    "fetch_history",
    "fetch_stats",
    "get_channels_for_broadcast",
    "set_channel_status",
    "delete_channel",
]


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    init_db()

