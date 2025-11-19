"""Backend package initialization for Post Channel Bot project."""

from pathlib import Path

# Ensure logs directory exists at import time so logging handlers can rely on it.
LOG_DIR = Path(__file__).resolve().parent.parent / "logs"
LOG_DIR.mkdir(parents=True, exist_ok=True)

__all__ = ["LOG_DIR"]

