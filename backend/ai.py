"""AI text generation helper with OpenAI/Groq support and retries."""

from __future__ import annotations

import asyncio
import logging
import os
from typing import Dict, List

import httpx
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

AI_PROVIDER = os.getenv("AI_PROVIDER", "openai").lower()
AI_API_KEY = os.getenv("AI_API_KEY", "")

CATEGORY_PROMPTS: Dict[str, List[str]] = {
    "news": [
        "O'zbek tilida texnologiya yangiliklarini 4 jumla bilan hikoya qiling.",
        "Markaziy Osiyodagi media uchun AI bo'yicha 3-4 jumlalik tezkor sharh yozing.",
    ],
    "prompt": [
        "Kontent yaratuvchilar uchun ijodiy prompt yozing.",
        "Telegram kanali uchun motivatsion prompt yarating.",
    ],
    "lesson": [
        "Digital marketing darsi uchun qisqa konspekt yozing.",
        "Kichik biznes egalari uchun foydali maslahatlarni 4 jumla bilan bering.",
    ],
    "tool": [
        "Yangi AI asbobini tushuntirib bering va 3 ta afzallikni sanang.",
        "Productivity servisi bo'yicha foydalanuvchi sharhini yozing.",
    ],
}

MAX_TOKENS = 400
TIMEOUT = 20
RETRIES = 2


class AIServiceError(RuntimeError):
    """Raised when AI provider fails after retries."""


def _build_prompt(category: str) -> str:
    samples = CATEGORY_PROMPTS.get(category)
    if not samples:
        raise ValueError(f"Unsupported category: {category}")
    return samples[0]


async def _call_openai(prompt: str) -> str:
    url = "https://api.openai.com/v1/chat/completions"
    headers = {"Authorization": f"Bearer {AI_API_KEY}"}
    payload = {
        "model": "gpt-4o-mini",
        "messages": [
            {
                "role": "system",
                "content": "Siz o'zbek tilida qisqa marketing postlarini yaratasiz.",
            },
            {"role": "user", "content": prompt},
        ],
        "max_tokens": MAX_TOKENS,
        "temperature": 0.7,
    }
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]


async def _call_groq(prompt: str) -> str:
    url = "https://api.groq.com/openai/v1/chat/completions"
    headers = {"Authorization": f"Bearer {AI_API_KEY}"}
    payload = {
        "model": "llama3-8b-8192",
        "messages": [
            {"role": "system", "content": "O'zbek tilida 3-6 jumla yozing."},
            {"role": "user", "content": prompt},
        ],
        "max_tokens": MAX_TOKENS,
    }
    async with httpx.AsyncClient(timeout=TIMEOUT) as client:
        resp = await client.post(url, headers=headers, json=payload)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"]


async def _generate_async(category: str) -> str:
    prompt = _build_prompt(category)
    if not AI_API_KEY:
        logger.warning("AI_API_KEY missing – returning fallback text")
        return f"{category.title()} haqida qisqa post yozish uchun AI kaliti kerak."

    provider_map = {
        "openai": _call_openai,
        "groq": _call_groq,
    }
    handler = provider_map.get(AI_PROVIDER)
    if not handler:
        raise AIServiceError(f"Unsupported AI provider: {AI_PROVIDER}")

    last_error: Exception | None = None
    for attempt in range(1, RETRIES + 1):
        try:
            text = await handler(prompt)
            return _clean_output(text)
        except Exception as exc:  # noqa: BLE001
            last_error = exc
            logger.exception("AI call failed (attempt %s/%s): %s", attempt, RETRIES, exc)
            await asyncio.sleep(1)
    raise AIServiceError(str(last_error))


def _clean_output(text: str) -> str:
    cleaned = " ".join(text.strip().split())
    sentences = cleaned.split(". ")
    return ". ".join(sentences[:6])[: MAX_TOKENS * 4]


def generate(category: str) -> str:
    """Public synchronous wrapper."""
    return asyncio.run(_generate_async(category))


__all__ = ["generate", "AIServiceError"]

