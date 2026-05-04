"""Inline-клавиатуры."""
from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup


def analyze_actions_keyboard(article: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="📊 График продаж",
                    callback_data=f"chart:{article}",
                ),
                InlineKeyboardButton(
                    text="📥 Excel",
                    callback_data=f"export:{article}",
                ),
            ],
            [
                InlineKeyboardButton(
                    text="🛒 Открыть на WB",
                    url=f"https://www.wildberries.ru/catalog/{article}/detail.aspx",
                ),
            ],
        ]
    )


def subscribe_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="⭐ Купить Premium",
                    callback_data="buy_premium",
                )
            ]
        ]
    )


def wb_link_keyboard(article: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text="Посмотреть на WB",
                    url=f"https://www.wildberries.ru/catalog/{article}/detail.aspx",
                )
            ]
        ]
    )
