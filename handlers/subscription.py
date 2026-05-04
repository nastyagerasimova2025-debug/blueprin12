"""Покупка Premium через Telegram Stars."""
from __future__ import annotations

import logging

from aiogram import F, Router
from aiogram.filters import Command
from aiogram.types import (
    CallbackQuery,
    LabeledPrice,
    Message,
    PreCheckoutQuery,
)

from config import SUBSCRIPTION
from database.db import db

router = Router(name="subscription")
logger = logging.getLogger(__name__)

PROVIDER_TOKEN_STARS = ""  # для Stars provider_token не используется


def _build_prices() -> list[LabeledPrice]:
    return [
        LabeledPrice(
            label=SUBSCRIPTION["title"],
            amount=int(SUBSCRIPTION["price_stars"]),
        )
    ]


@router.message(Command("subscribe"))
async def cmd_subscribe(message: Message) -> None:
    if message.from_user is None:
        return

    text = (
        "💎 <b>ВайлдШпион Premium</b>\n\n"
        f"Цена: ⭐ {SUBSCRIPTION['price_stars']} Stars "
        f"за {SUBSCRIPTION['duration_days']} дней.\n\n"
        "Что получаешь:\n"
        "• Безлимитный анализ товаров\n"
        "• Графики продаж за 90 дней\n"
        "• Анализ ниш (/niche)\n"
        "• Экспорт в Excel\n"
        "• Тренды и прогнозы"
    )
    await message.answer(text)
    await _send_invoice(message)


@router.callback_query(F.data == "buy_premium")
async def cb_buy_premium(call: CallbackQuery) -> None:
    await call.answer()
    if call.message is None:
        return
    await _send_invoice(call.message)


async def _send_invoice(message: Message) -> None:
    await message.answer_invoice(
        title=SUBSCRIPTION["title"],
        description=SUBSCRIPTION["description"],
        payload="wildshpion_premium",
        provider_token=PROVIDER_TOKEN_STARS,
        currency="XTR",  # Telegram Stars
        prices=_build_prices(),
        start_parameter="buy_premium",
    )


@router.pre_checkout_query()
async def pre_checkout(query: PreCheckoutQuery) -> None:
    await query.answer(ok=True)


@router.message(F.successful_payment)
async def successful_payment(message: Message) -> None:
    user = message.from_user
    if user is None:
        return
    await db.set_premium(user.id, days=int(SUBSCRIPTION["duration_days"]))
    logger.info("User %s bought premium", user.id)
    await message.answer(
        "🎉 <b>Premium активирован!</b>\n\n"
        f"Действует {SUBSCRIPTION['duration_days']} дней. "
        "Теперь тебе доступны безлимитные анализы, графики, ниши и Excel.\n\n"
        "Спасибо, что поддержал проект! 💚"
    )
