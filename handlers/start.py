"""Хэндлеры /start, /help, /status."""
from __future__ import annotations

from datetime import datetime

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from config import config
from database.db import db

router = Router(name="start")


WELCOME_TEXT = (
    "🕵️ <b>ВайлдШпион</b> — анализ продаж на Wildberries.\n\n"
    "Я помогу узнать, сколько продаёт ЛЮБОЙ товар на WB и какая у него выручка.\n"
    "Алгоритм считает разницу остатков, чтобы оценить дневные продажи.\n\n"
    "<b>Как пользоваться:</b>\n"
    "• /analyze <code>123456789</code> — анализ товара по артикулу\n"
    "• /chart <code>123456789</code> — график продаж за 30 дней (Premium)\n"
    "• /niche <code>беспроводные наушники</code> — топ ниши (Premium)\n"
    "• /export <code>123456789</code> — Excel с данными (Premium)\n"
    "• /subscribe — купить Premium\n"
    "• /status — мой статус и лимиты\n"
    "• /help — помощь\n\n"
    f"💡 На бесплатном тарифе доступно {config.free_daily_limit} анализа в день."
)

HELP_TEXT = (
    "🤔 <b>Как пользоваться ВайлдШпионом</b>\n\n"
    "1. Найди артикул на Wildberries — это число в URL товара.\n"
    "   Пример: <code>https://www.wildberries.ru/catalog/123456789/detail.aspx</code>\n"
    "   → артикул <code>123456789</code>.\n"
    "2. Отправь команду <code>/analyze 123456789</code>.\n"
    "3. Получи продажи, выручку, остатки и тренд.\n\n"
    "Чтобы получить графики, анализ ниши и Excel — оформи Premium:\n"
    "/subscribe"
)


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    user = message.from_user
    if user is None:
        return
    await db.get_or_create_user(user.id, user.username)
    await message.answer(WELCOME_TEXT)


@router.message(Command("help"))
async def cmd_help(message: Message) -> None:
    await message.answer(HELP_TEXT)


@router.message(Command("status"))
async def cmd_status(message: Message) -> None:
    user = message.from_user
    if user is None:
        return
    db_user = await db.get_or_create_user(user.id, user.username)
    is_premium = await db.is_user_premium(user.id)
    daily = await db.get_daily_analyses(user.id)

    if is_premium:
        until = db_user.premium_until or "—"
        try:
            until_human = datetime.fromisoformat(until).strftime("%d.%m.%Y")
        except (ValueError, TypeError):
            until_human = until
        text = (
            "👤 <b>Твой статус</b>\n\n"
            "💎 Premium активен\n"
            f"📅 Действует до: {until_human}\n"
            "📈 Анализов сегодня: безлимит"
        )
    else:
        remaining = max(config.free_daily_limit - daily, 0)
        text = (
            "👤 <b>Твой статус</b>\n\n"
            "🆓 Бесплатный тариф\n"
            f"📈 Сегодня использовано: {daily} / {config.free_daily_limit}\n"
            f"⏳ Осталось: {remaining}\n\n"
            "Оформи Premium: /subscribe"
        )
    await message.answer(text)
