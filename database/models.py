"""Описание схемы базы данных и dataclass-моделей."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

SCHEMA: tuple[str, ...] = (
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY,
        telegram_id INTEGER UNIQUE NOT NULL,
        username TEXT,
        is_premium INTEGER DEFAULT 0,
        premium_until TEXT,
        daily_analyses INTEGER DEFAULT 0,
        last_analysis_date TEXT,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS stock_snapshots (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        article TEXT NOT NULL,
        stock_total INTEGER,
        price INTEGER,
        price_sale INTEGER,
        sale_percent INTEGER,
        rating REAL,
        reviews_count INTEGER,
        recorded_at TEXT DEFAULT CURRENT_TIMESTAMP
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS sales_stats (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        article TEXT NOT NULL,
        date TEXT NOT NULL,
        sales_count INTEGER DEFAULT 0,
        revenue INTEGER DEFAULT 0,
        avg_price INTEGER,
        UNIQUE(article, date)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS watched_articles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        article TEXT UNIQUE NOT NULL,
        product_name TEXT,
        seller_name TEXT,
        category TEXT,
        first_seen TEXT DEFAULT CURRENT_TIMESTAMP,
        last_updated TEXT
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS user_analyses (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        article TEXT,
        analyzed_at TEXT DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (user_id) REFERENCES users(id)
    );
    """,
)

INDEXES: tuple[str, ...] = (
    "CREATE INDEX IF NOT EXISTS idx_snapshots_article_recorded "
    "ON stock_snapshots(article, recorded_at);",
    "CREATE INDEX IF NOT EXISTS idx_sales_article_date "
    "ON sales_stats(article, date);",
    "CREATE INDEX IF NOT EXISTS idx_user_analyses_user "
    "ON user_analyses(user_id, analyzed_at);",
)


@dataclass
class User:
    id: int
    telegram_id: int
    username: Optional[str]
    is_premium: int
    premium_until: Optional[str]
    daily_analyses: int
    last_analysis_date: Optional[str]
    created_at: Optional[str]


@dataclass
class StockSnapshot:
    id: int
    article: str
    stock_total: Optional[int]
    price: Optional[int]
    price_sale: Optional[int]
    sale_percent: Optional[int]
    rating: Optional[float]
    reviews_count: Optional[int]
    recorded_at: Optional[str]


@dataclass
class SalesDay:
    article: str
    date: str
    sales_count: int
    revenue: int
    avg_price: Optional[int]


@dataclass
class WatchedArticle:
    id: int
    article: str
    product_name: Optional[str]
    seller_name: Optional[str]
    category: Optional[str]
    first_seen: Optional[str]
    last_updated: Optional[str]
