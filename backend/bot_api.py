"""Wrapper around Telegram Bot API interactions."""

from __future__ import annotations

import logging
import os
from typing import Tuple

import requests
from dotenv import load_dotenv

load_dotenv()

logger = logging.getLogger(__name__)

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_ID = os.getenv("ADMIN_ID", "")
TELEGRAM_API = f"https://api.telegram.org/bot{BOT_TOKEN}"


def _post(method: str, payload: dict) -> Tuple[bool, str | None]:
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN missing – cannot call Telegram API")
        return False, "BOT_TOKEN missing"
    try:
        response = requests.post(f"{TELEGRAM_API}/{method}", json=payload, timeout=15)
        data = response.json()
        if not data.get("ok"):
            error = data.get("description", "Unknown error")
            logger.error("Telegram API error: %s", error)
            return False, error
        return True, None
    except requests.RequestException as exc:  # noqa: WPS329
        logger.exception("Telegram request failed: %s", exc)
        return False, str(exc)


def publish_to_channel(chat_id: int, text: str) -> Tuple[bool, str | None]:
    """Send a message to a Telegram channel."""
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": False,
    }
    return _post("sendMessage", payload)


def notify_admin(text: str) -> None:
    """Send a notification to admin if ADMIN_ID is configured."""
    if not ADMIN_ID:
        logger.info("ADMIN_ID not configured; skipping admin notification")
        return
    success, error = publish_to_channel(int(ADMIN_ID), text)
    if not success:
        logger.error("Failed to notify admin: %s", error)


__all__ = ["publish_to_channel", "notify_admin"]

