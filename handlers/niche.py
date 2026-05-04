"""Анализ ниши (Premium): /niche <запрос>."""
from __future__ import annotations

import logging

from aiogram import Router
from aiogram.filters import Command, CommandObject
from aiogram.types import Message

from analytics.top_products import top_products_in_niche
from database.db import db
from keyboards.inline import subscribe_keyboard
from parsers.wb_search import search_by_query
from parsers.wb_api import WBApiError
from utils.formatting import format_niche_message

router = Router(name="niche")
logger = logging.getLogger(__name__)


@router.message(Command("niche"))
async def cmd_niche(message: Message, command: CommandObject) -> None:
    user = message.from_user
    if user is None:
        return
    query = (command.args or "").strip()
    if not query:
        await message.answer(
            "❓ Укажи запрос. Пример: <code>/niche беспроводные наушники</code>"
        )
        return

    is_premium = await db.is_user_premium(user.id)
    if not is_premium:
        await message.answer(
            format_niche_message(query, {"top": [], "found_total": 0,
                                          "avg_revenue": 0, "avg_sales": 0,
                                          "avg_price": 0,
                                          "competition": "—"}, False),
            reply_markup=subscribe_keyboard(),
        )
        return

    await message.answer(f"🔍 Ищу товары по запросу «{query}»…")
    try:
        products = await search_by_query(query, limit=100)
    except WBApiError as exc:
        logger.warning("WB search error: %s", exc)
        await message.answer(
            "⚠️ WB временно недоступен. Попробуй через несколько минут."
        )
        return

    if not products:
        await message.answer(f"❌ По запросу «{query}» ничего не найдено.")
        return

    summary = top_products_in_niche(products, limit=10)
    await message.answer(
        format_niche_message(query, summary, True),
        disable_web_page_preview=True,
    )
