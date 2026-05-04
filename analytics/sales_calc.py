"""Расчёт продаж по разнице остатков между снимками."""
from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any, Optional

from database.db import Database


def _avg_price_from_snapshots(snapshots: list[dict[str, Any]]) -> Optional[int]:
    prices = [
        s.get("price_sale") for s in snapshots if s.get("price_sale")
    ]
    if not prices:
        prices = [s.get("price") for s in snapshots if s.get("price")]
    if not prices:
        return None
    return int(sum(prices) // len(prices))


def _sales_from_snapshots(snapshots: list[dict[str, Any]]) -> int:
    """Сумма падений остатка между соседними снимками."""
    total = 0
    for i in range(1, len(snapshots)):
        prev_stock = snapshots[i - 1].get("stock_total")
        curr_stock = snapshots[i].get("stock_total")
        if prev_stock is None or curr_stock is None:
            continue
        diff = prev_stock - curr_stock
        if diff > 0:
            total += diff
    return total


async def calculate_daily_sales(
    db: Database, article: str, day: str
) -> dict[str, Any]:
    """Берём снимки остатков за день, считаем падения = продажи."""
    snapshots = await db.get_snapshots_for_date(article, day)
    sales_count = _sales_from_snapshots(snapshots)
    avg_price = _avg_price_from_snapshots(snapshots)
    revenue = sales_count * (avg_price or 0)
    return {
        "date": day,
        "sales_count": sales_count,
        "revenue": revenue,
        "avg_price": avg_price,
    }


async def calculate_today_sales(
    db: Database, article: str
) -> dict[str, Any]:
    return await calculate_daily_sales(db, article, date.today().isoformat())


async def calculate_period_sales(
    db: Database, article: str, days: int
) -> list[dict[str, Any]]:
    """Список дневных агрегатов за последние `days` дней (включая сегодня)."""
    today = date.today()
    start = today - timedelta(days=days - 1)
    results: list[dict[str, Any]] = []
    for offset in range(days):
        day = (start + timedelta(days=offset)).isoformat()
        snapshots = await db.get_snapshots_for_date(article, day)
        sales_count = _sales_from_snapshots(snapshots)
        avg_price = _avg_price_from_snapshots(snapshots)
        revenue = sales_count * (avg_price or 0)
        results.append(
            {
                "date": day,
                "sales_count": sales_count,
                "revenue": revenue,
                "avg_price": avg_price,
            }
        )
    return results


async def recalc_today(db: Database, article: str) -> None:
    """Пересчитываем агрегат за сегодня и сохраняем в sales_stats."""
    today = date.today().isoformat()
    daily = await calculate_daily_sales(db, article, today)
    await db.upsert_sales_day(
        article=article,
        day=today,
        sales_count=daily["sales_count"],
        revenue=daily["revenue"],
        avg_price=daily["avg_price"],
    )


def summarize_period(stats: list[dict[str, Any]]) -> dict[str, Any]:
    """Сложить продажи/выручку и посчитать среднюю цену."""
    sales = sum(s["sales_count"] for s in stats)
    revenue = sum(s["revenue"] for s in stats)
    avg_price = revenue // sales if sales else None
    return {"sales_count": sales, "revenue": revenue, "avg_price": avg_price}


def days_of_stock_left(
    stock_now: Optional[int], avg_daily_sales: Optional[float]
) -> Optional[int]:
    if stock_now is None or not avg_daily_sales:
        return None
    if avg_daily_sales <= 0:
        return None
    return max(int(stock_now / avg_daily_sales), 0)


def parse_iso_day(day: str) -> date:
    return datetime.strptime(day, "%Y-%m-%d").date()
