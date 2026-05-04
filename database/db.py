"""Асинхронный доступ к SQLite (aiosqlite)."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Iterable, Optional

import aiosqlite

from config import config

from . import models


class Database:
    """Тонкая обёртка над aiosqlite. Один коннект на всё приложение."""

    def __init__(self, path: Optional[str] = None) -> None:
        self._path = str(config.db_full_path) if path is None else path
        self._conn: Optional[aiosqlite.Connection] = None

    async def connect(self) -> None:
        if self._conn is not None:
            return
        self._conn = await aiosqlite.connect(self._path)
        self._conn.row_factory = aiosqlite.Row
        await self._conn.execute("PRAGMA journal_mode=WAL;")
        await self._conn.execute("PRAGMA foreign_keys=ON;")
        for stmt in models.SCHEMA:
            await self._conn.execute(stmt)
        for idx in models.INDEXES:
            await self._conn.execute(idx)
        await self._conn.commit()

    async def close(self) -> None:
        if self._conn is not None:
            await self._conn.close()
            self._conn = None

    @property
    def conn(self) -> aiosqlite.Connection:
        if self._conn is None:
            raise RuntimeError("Database not connected. Call connect() first.")
        return self._conn

    # ----------------------------- USERS -----------------------------

    async def get_or_create_user(
        self, telegram_id: int, username: Optional[str]
    ) -> models.User:
        await self.conn.execute(
            "INSERT OR IGNORE INTO users (telegram_id, username) VALUES (?, ?)",
            (telegram_id, username),
        )
        await self.conn.execute(
            "UPDATE users SET username = ? WHERE telegram_id = ? AND "
            "(username IS NULL OR username != ?)",
            (username, telegram_id, username),
        )
        await self.conn.commit()
        cur = await self.conn.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
        )
        row = await cur.fetchone()
        await cur.close()
        return _row_to_user(row)

    async def get_user(self, telegram_id: int) -> Optional[models.User]:
        cur = await self.conn.execute(
            "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
        )
        row = await cur.fetchone()
        await cur.close()
        return _row_to_user(row) if row else None

    async def is_user_premium(self, telegram_id: int) -> bool:
        user = await self.get_user(telegram_id)
        if user is None:
            return False
        if not user.is_premium:
            return False
        if not user.premium_until:
            return True
        try:
            until = datetime.fromisoformat(user.premium_until)
        except ValueError:
            return False
        return until >= datetime.utcnow()

    async def set_premium(self, telegram_id: int, days: int) -> None:
        until = (datetime.utcnow() + timedelta(days=days)).isoformat(
            timespec="seconds"
        )
        await self.conn.execute(
            "UPDATE users SET is_premium = 1, premium_until = ? "
            "WHERE telegram_id = ?",
            (until, telegram_id),
        )
        await self.conn.commit()

    async def increment_daily_analyses(self, telegram_id: int) -> int:
        today = date.today().isoformat()
        await self.conn.execute(
            "UPDATE users SET daily_analyses = CASE "
            "  WHEN last_analysis_date = ? THEN daily_analyses + 1 "
            "  ELSE 1 END, "
            "last_analysis_date = ? "
            "WHERE telegram_id = ?",
            (today, today, telegram_id),
        )
        await self.conn.commit()
        cur = await self.conn.execute(
            "SELECT daily_analyses FROM users WHERE telegram_id = ?",
            (telegram_id,),
        )
        row = await cur.fetchone()
        await cur.close()
        return int(row["daily_analyses"]) if row else 0

    async def get_daily_analyses(self, telegram_id: int) -> int:
        today = date.today().isoformat()
        user = await self.get_user(telegram_id)
        if user is None or user.last_analysis_date != today:
            return 0
        return int(user.daily_analyses)

    # ----------------------------- SNAPSHOTS -----------------------------

    async def add_snapshot(
        self,
        article: str,
        stock_total: Optional[int],
        price: Optional[int],
        price_sale: Optional[int],
        sale_percent: Optional[int],
        rating: Optional[float],
        reviews_count: Optional[int],
    ) -> None:
        await self.conn.execute(
            """
            INSERT INTO stock_snapshots
                (article, stock_total, price, price_sale, sale_percent,
                 rating, reviews_count)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                article,
                stock_total,
                price,
                price_sale,
                sale_percent,
                rating,
                reviews_count,
            ),
        )
        await self.conn.commit()

    async def get_snapshots_for_date(
        self, article: str, day: str
    ) -> list[dict[str, Any]]:
        cur = await self.conn.execute(
            """
            SELECT * FROM stock_snapshots
            WHERE article = ? AND substr(recorded_at, 1, 10) = ?
            ORDER BY recorded_at ASC
            """,
            (article, day),
        )
        rows = await cur.fetchall()
        await cur.close()
        return [dict(r) for r in rows]

    async def get_snapshots_in_range(
        self, article: str, start_day: str, end_day: str
    ) -> list[dict[str, Any]]:
        cur = await self.conn.execute(
            """
            SELECT * FROM stock_snapshots
            WHERE article = ?
              AND substr(recorded_at, 1, 10) BETWEEN ? AND ?
            ORDER BY recorded_at ASC
            """,
            (article, start_day, end_day),
        )
        rows = await cur.fetchall()
        await cur.close()
        return [dict(r) for r in rows]

    async def get_latest_snapshot(
        self, article: str
    ) -> Optional[dict[str, Any]]:
        cur = await self.conn.execute(
            """
            SELECT * FROM stock_snapshots
            WHERE article = ?
            ORDER BY recorded_at DESC
            LIMIT 1
            """,
            (article,),
        )
        row = await cur.fetchone()
        await cur.close()
        return dict(row) if row else None

    async def count_distinct_days(self, article: str) -> int:
        cur = await self.conn.execute(
            "SELECT COUNT(DISTINCT substr(recorded_at, 1, 10)) AS c "
            "FROM stock_snapshots WHERE article = ?",
            (article,),
        )
        row = await cur.fetchone()
        await cur.close()
        return int(row["c"]) if row else 0

    # ----------------------------- SALES STATS -----------------------------

    async def upsert_sales_day(
        self,
        article: str,
        day: str,
        sales_count: int,
        revenue: int,
        avg_price: Optional[int],
    ) -> None:
        await self.conn.execute(
            """
            INSERT INTO sales_stats (article, date, sales_count, revenue, avg_price)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(article, date) DO UPDATE SET
                sales_count = excluded.sales_count,
                revenue = excluded.revenue,
                avg_price = excluded.avg_price
            """,
            (article, day, sales_count, revenue, avg_price),
        )
        await self.conn.commit()

    async def get_sales_in_range(
        self, article: str, start_day: str, end_day: str
    ) -> list[dict[str, Any]]:
        cur = await self.conn.execute(
            """
            SELECT * FROM sales_stats
            WHERE article = ? AND date BETWEEN ? AND ?
            ORDER BY date ASC
            """,
            (article, start_day, end_day),
        )
        rows = await cur.fetchall()
        await cur.close()
        return [dict(r) for r in rows]

    # ----------------------------- WATCHED -----------------------------

    async def upsert_watched_article(
        self,
        article: str,
        product_name: Optional[str],
        seller_name: Optional[str],
        category: Optional[str],
    ) -> None:
        now = datetime.utcnow().isoformat(timespec="seconds")
        await self.conn.execute(
            """
            INSERT INTO watched_articles
                (article, product_name, seller_name, category, last_updated)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(article) DO UPDATE SET
                product_name = COALESCE(excluded.product_name, product_name),
                seller_name = COALESCE(excluded.seller_name, seller_name),
                category = COALESCE(excluded.category, category),
                last_updated = excluded.last_updated
            """,
            (article, product_name, seller_name, category, now),
        )
        await self.conn.commit()

    async def all_watched_articles(self) -> list[str]:
        cur = await self.conn.execute(
            "SELECT article FROM watched_articles ORDER BY article"
        )
        rows = await cur.fetchall()
        await cur.close()
        return [r["article"] for r in rows]

    async def watched_count(self) -> int:
        cur = await self.conn.execute(
            "SELECT COUNT(*) AS c FROM watched_articles"
        )
        row = await cur.fetchone()
        await cur.close()
        return int(row["c"]) if row else 0

    # ----------------------------- USER ANALYSES -----------------------------

    async def log_user_analysis(self, user_id: int, article: str) -> None:
        await self.conn.execute(
            "INSERT INTO user_analyses (user_id, article) VALUES (?, ?)",
            (user_id, article),
        )
        await self.conn.commit()

    async def analyses_today_total(self) -> int:
        today = date.today().isoformat()
        cur = await self.conn.execute(
            "SELECT COUNT(*) AS c FROM user_analyses "
            "WHERE substr(analyzed_at, 1, 10) = ?",
            (today,),
        )
        row = await cur.fetchone()
        await cur.close()
        return int(row["c"]) if row else 0

    async def top_analyzed_articles(
        self, limit: int = 10
    ) -> list[tuple[str, int]]:
        cur = await self.conn.execute(
            """
            SELECT article, COUNT(*) AS c FROM user_analyses
            GROUP BY article
            ORDER BY c DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = await cur.fetchall()
        await cur.close()
        return [(r["article"], int(r["c"])) for r in rows]

    # ----------------------------- ADMIN -----------------------------

    async def total_users(self) -> int:
        cur = await self.conn.execute("SELECT COUNT(*) AS c FROM users")
        row = await cur.fetchone()
        await cur.close()
        return int(row["c"]) if row else 0

    async def total_premium_users(self) -> int:
        now = datetime.utcnow().isoformat(timespec="seconds")
        cur = await self.conn.execute(
            "SELECT COUNT(*) AS c FROM users "
            "WHERE is_premium = 1 AND (premium_until IS NULL OR premium_until >= ?)",
            (now,),
        )
        row = await cur.fetchone()
        await cur.close()
        return int(row["c"]) if row else 0


def _row_to_user(row: Optional[Iterable[Any]]) -> Optional[models.User]:
    if row is None:
        return None
    return models.User(
        id=row["id"],
        telegram_id=row["telegram_id"],
        username=row["username"],
        is_premium=row["is_premium"],
        premium_until=row["premium_until"],
        daily_analyses=row["daily_analyses"],
        last_analysis_date=row["last_analysis_date"],
        created_at=row["created_at"],
    )


db = Database()
