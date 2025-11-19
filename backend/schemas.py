"""Pydantic schemas for request/response payloads."""

from __future__ import annotations

from datetime import date, datetime
from typing import List, Optional

from pydantic import BaseModel, Field, constr, validator

CategoryType = constr(regex="^(news|prompt|lesson|tool)$")


class ChannelBase(BaseModel):
    id: int = Field(..., description="Telegram channel ID (negative for channels).")
    title: str = Field(..., max_length=255)


class ChannelCreate(ChannelBase):
    added_date: Optional[date] = None


class ChannelRead(ChannelBase):
    added_date: date
    status: str

    class Config:
        orm_mode = True


class GenerateRequest(BaseModel):
    category: CategoryType
    language: str = Field("uz", regex="^(uz|en)$")


class GenerateResponse(BaseModel):
    text: str
    category: str
    preview: str
    post_id: int


class PostCreate(BaseModel):
    text: str
    category: str
    status: str = "draft"


class PublishTarget(BaseModel):
    channel_id: int
    status: str
    error: Optional[str] = None
    sent_at: datetime


class PostRead(BaseModel):
    id: int
    text: str
    category: str
    created_at: datetime
    status: str
    published_to: List[PublishTarget]

    class Config:
        orm_mode = True


class PublishRequest(BaseModel):
    text: str = Field(..., min_length=5, max_length=4000)
    channel_id: Optional[int] = None
    broadcast: bool = False
    post_id: Optional[int] = None

    @validator("text")
    def clean_text(cls, value: str) -> str:
        return value.strip()


class PublishResult(BaseModel):
    channel_id: int
    status: str
    error: Optional[str] = None


class PublishResponse(BaseModel):
    sent: int
    errors: List[str]
    results: List[PublishResult]


class HistoryResponse(BaseModel):
    items: List[PostRead]


class StatsResponse(BaseModel):
    posts: int
    channels: int
    top_channels: List[dict]


__all__ = [
    "ChannelCreate",
    "ChannelRead",
    "GenerateRequest",
    "GenerateResponse",
    "PublishRequest",
    "PublishResponse",
    "HistoryResponse",
    "StatsResponse",
    "PostCreate",
    "PostRead",
    "PublishResult",
    "PublishTarget",
]

