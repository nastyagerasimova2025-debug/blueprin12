"""Анализ товара (/analyze) и связанные callback'и (график, Excel)."""
from __future__ import annotations

import logging
import re
from datetime import date, timedelta
from typing import Optional

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command, CommandObject
from aiogram.types import (
    BufferedInputFile,
    CallbackQuery,
    Message,
)

from analytics.sales_calc import (
    calculate_daily_sales,
    calculate_period_sales,
    days_of_stock_left,
    summarize_period,
)
from analytics.trends import sales_trend
from config import PREMIUM_LIMITS, config
from database.db import db
from keyboards.inline import analyze_actions_keyboard, subscribe_keyboard
from parsers.wb_api import WBApiError, fetch_product
from utils.charts import build_sales_chart
from utils.excel_export import build_excel_report
from utils.formatting import format_analyze_message

router = Router(name="analyze")
logger = logging.getLogger(__name__)

ARTICLE_RE = re.compile(r"\b(\d{5,12})\b")


def _extract_article(text: Optional[str]) -> Optional[str]:
    if not text:
        return None
    match = ARTICLE_RE.search(text)
    return match.group(1) if match else None


async def _ensure_can_analyze(telegram_id: int) -> tuple[bool, str]:
    if await db.is_user_premium(telegram_id):
        return True, ""
    daily = await db.get_daily_analyses(telegram_id)
    if daily >= config.free_daily_limit:
        return False, (
            f"⛔ Лимит {config.free_daily_limit} анализа в день исчерпан. "
            "Обновится завтра — или перейди на Premium: /subscribe"
        )
    return True, ""


@router.message(Command("analyze"))
async def cmd_analyze(message: Message, command: CommandObject) -> None:
    user = message.from_user
    if user is None:
        return
    article = _extract_article(command.args) or _extract_article(message.text)
    if not article:
        await message.answer(
            "❓ Укажи артикул товара. Пример: <code>/analyze 123456789</code>"
        )
        return

    db_user = await db.get_or_create_user(user.id, user.username)
    can, reason = await _ensure_can_analyze(user.id)
    if not can:
        await message.answer(reason, reply_markup=subscribe_keyboard())
        return

    await message.answer("🔍 Запрашиваю данные с Wildberries…")

    try:
        product = await fetch_product(article)
    except WBApiError as exc:
        logger.warning("WB API error for %s: %s", article, exc)
        await message.answer(
            "⚠️ WB временно недоступен. Попробуй через несколько минут."
        )
        return

    if product is None:
        await message.answer(
            "❌ Товар не найден. Проверь артикул — это число из URL товара на WB."
        )
        return

    # Сохраняем снимок и заносим в наблюдаемые
    await db.add_snapshot(
        article=product["article"],
        stock_total=product.get("stock_total"),
        price=product.get("price"),
        price_sale=product.get("price_sale"),
        sale_percent=product.get("sale_percent"),
        rating=product.get("rating"),
        reviews_count=product.get("reviews_count"),
    )
    await db.upsert_watched_article(
        article=product["article"],
        product_name=product.get("product_name"),
        seller_name=product.get("seller_name"),
        category=product.get("category"),
    )

    # Считаем расходимость по дням
    is_premium = await db.is_user_premium(user.id)
    history_days = (
        PREMIUM_LIMITS["history_days"] if is_premium else 30
    )
    period = await calculate_period_sales(db, article, history_days)
    today = period[-1] if period else {"sales_count": 0, "revenue": 0, "avg_price": None}
    yesterday = period[-2] if len(period) >= 2 else {"sales_count": 0, "revenue": 0, "avg_price": None}

    week_total = sum(
        s["sales_count"] for s in period[-7:]
    )
    month_total = sum(s["sales_count"] for s in period[-30:])
    month_revenue = sum(s["revenue"] for s in period[-30:])

    avg_daily_sales = (month_total / 30) if month_total else 0
    avg_daily_revenue = (month_revenue / 30) if month_revenue else 0
    weekly_revenue = int(avg_daily_revenue * 7)
    daily_revenue_today = (
        today["revenue"] if today.get("revenue") else int(avg_daily_revenue)
    )

    days_left = days_of_stock_left(product.get("stock_total"), avg_daily_sales)

    has_enough = await db.count_distinct_days(article) >= config.min_days_for_stats
    trend_label = sales_trend(period[-30:])["label"]

    text = format_analyze_message(
        product=product,
        today=today,
        yesterday=yesterday,
        week_total=week_total,
        month_total=month_total,
        month_revenue=month_revenue,
        daily_revenue=daily_revenue_today,
        weekly_revenue=weekly_revenue,
        stock_now=product.get("stock_total"),
        days_left=days_left,
        rating=product.get("rating"),
        reviews_count=product.get("reviews_count"),
        trend_label=trend_label,
        has_enough_data=has_enough,
    )

    await db.increment_daily_analyses(user.id)
    await db.log_user_analysis(db_user.id, article)

    await message.answer(
        text,
        reply_markup=analyze_actions_keyboard(article),
        disable_web_page_preview=True,
    )


@router.message(Command("chart"))
async def cmd_chart(message: Message, command: CommandObject) -> None:
    user = message.from_user
    if user is None:
        return
    article = _extract_article(command.args) or _extract_article(message.text)
    if not article:
        await message.answer(
            "❓ Укажи артикул. Пример: <code>/chart 123456789</code>"
        )
        return
    if not await db.is_user_premium(user.id):
        await message.answer(
            "🔒 График продаж доступен только Premium. /subscribe",
            reply_markup=subscribe_keyboard(),
        )
        return
    await _send_chart(message, article)


@router.message(Command("export"))
async def cmd_export(message: Message, command: CommandObject) -> None:
    user = message.from_user
    if user is None:
        return
    article = _extract_article(command.args) or _extract_article(message.text)
    if not article:
        await message.answer(
            "❓ Укажи артикул. Пример: <code>/export 123456789</code>"
        )
        return
    if not await db.is_user_premium(user.id):
        await message.answer(
            "🔒 Экспорт в Excel доступен только Premium. /subscribe",
            reply_markup=subscribe_keyboard(),
        )
        return
    await _send_excel(message, article)


@router.callback_query(F.data.startswith("chart:"))
async def cb_chart(call: CallbackQuery) -> None:
    article = call.data.split(":", 1)[1] if call.data else ""
    if not article or call.from_user is None:
        await call.answer()
        return
    if not await db.is_user_premium(call.from_user.id):
        await call.answer(
            "🔒 Только для Premium. Купите подписку: /subscribe",
            show_alert=True,
        )
        return
    await call.answer("Готовлю график…")
    if call.message:
        await _send_chart(call.message, article)


@router.callback_query(F.data.startswith("export:"))
async def cb_export(call: CallbackQuery) -> None:
    article = call.data.split(":", 1)[1] if call.data else ""
    if not article or call.from_user is None:
        await call.answer()
        return
    if not await db.is_user_premium(call.from_user.id):
        await call.answer(
            "🔒 Только для Premium. Купите подписку: /subscribe",
            show_alert=True,
        )
        return
    await call.answer("Готовлю Excel…")
    if call.message:
        await _send_excel(call.message, article)


async def _send_chart(message: Message, article: str) -> None:
    snapshot = await db.get_latest_snapshot(article)
    name = ""
    if snapshot:
        name = ""  # имя товара хранится в watched_articles
    period = await calculate_period_sales(db, article, 30)
    if not any(s["sales_count"] or s["revenue"] for s in period):
        try:
            await message.answer(
                "ℹ️ Пока недостаточно данных для графика. "
                "Бот собирает остатки каждые 4 часа — попробуй чуть позже."
            )
        except TelegramBadRequest:
            pass
        return

    png = build_sales_chart(article=article, product_name=name, daily_stats=period)
    await message.answer_photo(
        BufferedInputFile(png, filename=f"chart_{article}.png"),
        caption=f"📊 График продаж за 30 дней — артикул {article}",
    )


async def _send_excel(message: Message, article: str) -> None:
    today = date.today()
    start = (today - timedelta(days=PREMIUM_LIMITS["history_days"] - 1)).isoformat()
    end = today.isoformat()

    snapshots = await db.get_snapshots_in_range(article, start, end)
    period = await calculate_period_sales(db, article, PREMIUM_LIMITS["history_days"])
    summary = summarize_period(period)

    last = await db.get_latest_snapshot(article)
    product = {
        "article": article,
        "product_name": "",
        "seller_name": "",
        "category": "",
        "rating": last.get("rating") if last else None,
        "reviews_count": last.get("reviews_count") if last else None,
        "price": last.get("price") if last else None,
        "price_sale": last.get("price_sale") if last else None,
        "sale_percent": last.get("sale_percent") if last else None,
        "stock_total": last.get("stock_total") if last else None,
    }

    xlsx_bytes = build_excel_report(
        product=product,
        daily_stats=period,
        snapshots=snapshots,
        summary=summary,
    )
    await message.answer_document(
        BufferedInputFile(xlsx_bytes, filename=f"wildshpion_{article}.xlsx"),
        caption=f"📥 Отчёт по артикулу {article}",
    )
