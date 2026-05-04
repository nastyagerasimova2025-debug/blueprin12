"""Админская панель: /admin (доступна только ADMIN_ID)."""
from __future__ import annotations

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from config import config
from database.db import db
from utils.formatting import format_int, format_money

router = Router(name="admin")


@router.message(Command("admin"))
async def cmd_admin(message: Message) -> None:
    user = message.from_user
    if user is None or user.id != config.admin_id:
        return

    total_users = await db.total_users()
    premium_users = await db.total_premium_users()
    analyses_today = await db.analyses_today_total()
    watched = await db.watched_count()
    top = await db.top_analyzed_articles(limit=5)

    monthly_revenue_rub = (
        # ~1 ₽ ≈ 1 ⭐ для оценки. Telegram Stars не даёт точного курса.
        premium_users * config.premium_price_stars
    )

    premium_pct = (
        round(premium_users * 100 / total_users) if total_users else 0
    )

    lines = [
        "📊 <b>ВайлдШпион — Статистика</b>\n",
        f"👥 Пользователей: {format_int(total_users)}",
        f"💎 Premium: {format_int(premium_users)} ({premium_pct}%)",
        f"📈 Анализов сегодня: {format_int(analyses_today)}",
        f"🔍 Товаров в мониторинге: {format_int(watched)}",
        f"💰 Доход за месяц (оценка): ~{format_money(monthly_revenue_rub)}\n",
        "<b>Топ артикулов (самые популярные):</b>",
    ]
    if top:
        for i, (article, count) in enumerate(top, start=1):
            lines.append(f"{i}. {article} — {count} анализов")
    else:
        lines.append("— пока нет анализов —")

    await message.answer("\n".join(lines))
