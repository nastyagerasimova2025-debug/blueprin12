"""Загрузка конфигурации из .env."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _int(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Config:
    bot_token: str = field(default_factory=lambda: os.getenv("BOT_TOKEN", ""))
    admin_id: int = field(default_factory=lambda: _int("ADMIN_ID", 0))
    db_path: str = field(
        default_factory=lambda: os.getenv("DB_PATH", "database/bot.db")
    )
    free_daily_limit: int = field(
        default_factory=lambda: _int("FREE_DAILY_LIMIT", 3)
    )
    premium_price_stars: int = field(
        default_factory=lambda: _int("PREMIUM_PRICE_STARS", 600)
    )
    stock_check_interval_hours: int = field(
        default_factory=lambda: _int("STOCK_CHECK_INTERVAL_HOURS", 4)
    )
    min_days_for_stats: int = field(
        default_factory=lambda: _int("MIN_DAYS_FOR_STATS", 3)
    )

    @property
    def db_full_path(self) -> Path:
        path = Path(self.db_path)
        if not path.is_absolute():
            path = BASE_DIR / path
        path.parent.mkdir(parents=True, exist_ok=True)
        return path


SUBSCRIPTION = {
    "title": "ВайлдШпион Premium",
    "description": (
        "Безлимитный анализ, графики продаж, анализ ниш, экспорт Excel"
    ),
    "price_stars": 600,
    "duration_days": 30,
}

FREE_LIMITS = {
    "daily_analyses": 3,
    "history_days": 3,
    "features": ["базовый анализ"],
}

PREMIUM_LIMITS = {
    "daily_analyses": 999,
    "history_days": 90,
    "features": ["анализ", "графики", "анализ ниши", "excel", "тренды"],
}

config = Config()
