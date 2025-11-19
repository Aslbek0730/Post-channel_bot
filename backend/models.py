"""SQLAlchemy ORM models for the Post Channel Bot backend."""

from datetime import date, datetime
from typing import Optional

from sqlalchemy import (
    Column,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


class Channel(Base):
    """Represents a Telegram channel that the bot can publish to."""

    __tablename__ = "channels"

    id = Column(Integer, primary_key=True, autoincrement=False)
    title = Column(String(255), nullable=False)
    added_date = Column(Date, default=date.today, nullable=False)
    status = Column(
        String(32),
        default="active",
        nullable=False,
        doc="active|blocked|unknown – used to block publishing attempts.",
    )

    publish_records = relationship(
        "PostPublish",
        back_populates="channel",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class Post(Base):
    """Represents a generated or drafted post."""

    __tablename__ = "posts"

    id = Column(Integer, primary_key=True, autoincrement=True)
    text = Column(Text, nullable=False)
    category = Column(String(64), nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    status = Column(
        Enum("draft", "published", "cancelled", name="post_status"),
        default="draft",
        nullable=False,
    )
    scheduled_for = Column(DateTime, nullable=True)
    language = Column(String(8), default="uz", nullable=False)

    publish_records = relationship(
        "PostPublish",
        back_populates="post",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class PostPublish(Base):
    """Stores per-channel publication attempts for a post."""

    __tablename__ = "post_publish"

    id = Column(Integer, primary_key=True, autoincrement=True)
    post_id = Column(Integer, ForeignKey("posts.id", ondelete="CASCADE"), nullable=False)
    channel_id = Column(
        Integer, ForeignKey("channels.id", ondelete="CASCADE"), nullable=False
    )
    sent_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    status = Column(
        Enum("pending", "sent", "failed", name="publish_status"),
        default="pending",
        nullable=False,
    )
    error = Column(Text, nullable=True)

    post = relationship("Post", back_populates="publish_records")
    channel = relationship("Channel", back_populates="publish_records")


__all__ = ["Base", "Channel", "Post", "PostPublish"]

