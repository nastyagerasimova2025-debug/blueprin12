"""Снятие остатков по расписанию (каждые N часов) для всех watched_articles."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from analytics.sales_calc import recalc_today
from config import config
from database.db import db
from parsers.wb_api import WBApiError, fetch_products

logger = logging.getLogger(__name__)

CHUNK_SIZE = 50  # WB разрешает запрашивать пачкой


async def _process_chunk(chunk: list[str]) -> int:
    try:
        products = await fetch_products(chunk)
    except WBApiError as exc:
        logger.warning("WB API failed for chunk %s…: %s", chunk[:3], exc)
        return 0

    seen = 0
    for p in products:
        article = p["article"]
        await db.add_snapshot(
            article=article,
            stock_total=p.get("stock_total"),
            price=p.get("price"),
            price_sale=p.get("price_sale"),
            sale_percent=p.get("sale_percent"),
            rating=p.get("rating"),
            reviews_count=p.get("reviews_count"),
        )
        await db.upsert_watched_article(
            article=article,
            product_name=p.get("product_name"),
            seller_name=p.get("seller_name"),
            category=p.get("category"),
        )
        await recalc_today(db, article)
        seen += 1
    return seen


async def grab_all_snapshots() -> dict[str, Any]:
    """Снимает остатки для всех watched_articles. Возвращает короткий отчёт."""
    articles = await db.all_watched_articles()
    if not articles:
        logger.info("scheduler: no watched articles yet")
        return {"watched": 0, "captured": 0}

    total_captured = 0
    for i in range(0, len(articles), CHUNK_SIZE):
        chunk = articles[i : i + CHUNK_SIZE]
        captured = await _process_chunk(chunk)
        total_captured += captured
        await asyncio.sleep(1)  # лёгкий рейт-лимит

    logger.info(
        "scheduler: captured %s/%s articles", total_captured, len(articles)
    )
    return {"watched": len(articles), "captured": total_captured}


def start_scheduler() -> AsyncIOScheduler:
    scheduler = AsyncIOScheduler(timezone="UTC")
    scheduler.add_job(
        grab_all_snapshots,
        trigger="interval",
        hours=config.stock_check_interval_hours,
        next_run_time=None,
        id="grab_all_snapshots",
        coalesce=True,
        max_instances=1,
    )
    scheduler.start()
    logger.info(
        "Scheduler started: stock snapshots every %s hours",
        config.stock_check_interval_hours,
    )
    return scheduler
