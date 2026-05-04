"""Форматирование сообщений и чисел для бота."""
from __future__ import annotations

from typing import Any, Optional


def format_money(value: Optional[int]) -> str:
    if value is None:
        return "—"
    return f"{int(value):,}".replace(",", " ") + " ₽"


def format_int(value: Optional[int]) -> str:
    if value is None:
        return "—"
    return f"{int(value):,}".replace(",", " ")


def format_analyze_message(
    product: dict[str, Any],
    today: dict[str, Any],
    yesterday: dict[str, Any],
    week_total: int,
    month_total: int,
    month_revenue: int,
    daily_revenue: int,
    weekly_revenue: int,
    stock_now: Optional[int],
    days_left: Optional[int],
    rating: Optional[float],
    reviews_count: Optional[int],
    trend_label: str,
    has_enough_data: bool,
) -> str:
    name = product.get("product_name") or "Без названия"
    article = product.get("article") or "—"
    seller = product.get("seller_name") or "—"
    category = product.get("category") or "—"
    price = product.get("price")
    price_sale = product.get("price_sale")
    sale_percent = product.get("sale_percent") or 0

    if price and price_sale and price > price_sale:
        price_line = (
            f"💰 Цена: {format_money(price)} → "
            f"{format_money(price_sale)} (-{sale_percent}%)"
        )
    elif price_sale:
        price_line = f"💰 Цена: {format_money(price_sale)}"
    else:
        price_line = "💰 Цена: —"

    days_left_str = f"{days_left} дн." if days_left is not None else "—"

    rating_part = (
        f"⭐ Рейтинг: {rating:.1f} ({format_int(reviews_count)} отзывов)"
        if rating is not None
        else "⭐ Рейтинг: —"
    )

    note = (
        ""
        if has_enough_data
        else (
            "\nℹ️ Собираем данные по этому товару. "
            "Полный анализ будет через 3 дня. Пока показываем что есть.\n"
        )
    )

    text = (
        f"📊 <b>Анализ товара на Wildberries</b>\n\n"
        f"<b>{name}</b>\n"
        f"🆔 Артикул: <code>{article}</code>\n"
        f"🏪 Продавец: {seller}\n"
        f"📂 Категория: {category}\n\n"
        f"{price_line}\n\n"
        f"📈 <b>Продажи (расчёт по остаткам):</b>\n"
        f"├ Сегодня: ~{format_int(today['sales_count'])} шт\n"
        f"├ Вчера: ~{format_int(yesterday['sales_count'])} шт\n"
        f"├ За 7 дней: ~{format_int(week_total)} шт\n"
        f"└ За 30 дней: ~{format_int(month_total)} шт\n\n"
        f"💵 <b>Выручка продавца:</b>\n"
        f"├ В день: ~{format_money(daily_revenue)}\n"
        f"├ В неделю: ~{format_money(weekly_revenue)}\n"
        f"└ В месяц: ~{format_money(month_revenue)}\n\n"
        f"📦 Остатки сейчас: {format_int(stock_now)} шт\n"
        f"⏳ Хватит примерно на: {days_left_str}\n\n"
        f"{rating_part}\n"
        f"📊 Тренд продаж: {trend_label}\n\n"
        f"{note}"
        f"<i>Данные расчётные, основаны на динамике остатков</i>"
    )
    return text


def format_niche_message(
    query: str,
    summary: dict[str, Any],
    is_premium: bool,
) -> str:
    if not is_premium:
        return (
            "🔒 Анализ ниши доступен только Premium подписчикам.\n\n"
            "Используйте /subscribe чтобы оформить Premium."
        )

    top = summary["top"]
    if not top:
        return f"❌ По запросу «{query}» ничего не найдено."

    lines = [
        f"🎯 <b>Топ товаров в нише:</b> «{query}»\n",
        f"Найдено {format_int(summary['found_total'])} товаров. "
        f"Топ по продажам:\n",
    ]
    for i, item in enumerate(top, start=1):
        name = item.get("product_name") or "Без названия"
        article = item.get("article") or "—"
        rating = item.get("rating")
        rating_str = f"{rating:.1f}" if rating is not None else "—"
        price = item.get("price_sale") or item.get("price")
        lines.append(
            f"\n<b>{i}. {name}</b>\n"
            f"   🆔 {article} | ⭐ {rating_str} | 💰 {format_money(price)}\n"
            f"   📈 ~{format_int(item['monthly_sales'])} шт/мес | "
            f"💵 ~{format_money(item['monthly_revenue'])}/мес"
        )

    lines.append(
        "\n\n📊 <b>Статистика ниши:</b>\n"
        f"├ Средняя выручка топ-10: ~{format_money(summary['avg_revenue'])}/мес\n"
        f"├ Средние продажи топ-10: ~{format_int(summary['avg_sales'])} шт/мес\n"
        f"├ Средняя цена: {format_money(summary['avg_price'])}\n"
        f"└ Конкуренция: {summary['competition']}"
    )
    return "".join(lines)
