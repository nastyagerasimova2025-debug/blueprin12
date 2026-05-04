"""Поиск топа товаров в нише с грубой оценкой выручки."""
from __future__ import annotations

from typing import Any


def _estimate_monthly_sales(item: dict[str, Any]) -> int:
    """Грубая оценка по числу отзывов: чем больше отзывов, тем больше продаж.

    WB не отдаёт прямую статистику продаж, поэтому используем простое
    правило: ~3% покупателей оставляют отзыв, и принимаем ~6 месяцев
    среднего жизненного цикла отзыва.
    """
    reviews = int(item.get("reviews_count") or 0)
    if reviews <= 0:
        return 0
    estimated_total = reviews * 33  # ~3% отзывов
    monthly = estimated_total // 6
    return max(monthly, 0)


def _estimate_monthly_revenue(item: dict[str, Any]) -> int:
    monthly = _estimate_monthly_sales(item)
    price = item.get("price_sale") or item.get("price") or 0
    return int(monthly * price)


def top_products_in_niche(
    products: list[dict[str, Any]], limit: int = 10
) -> dict[str, Any]:
    """Считает оценки продаж/выручки и возвращает топ + статистику ниши."""
    enriched = []
    for p in products:
        monthly_sales = _estimate_monthly_sales(p)
        monthly_revenue = _estimate_monthly_revenue(p)
        enriched.append(
            {
                **p,
                "monthly_sales": monthly_sales,
                "monthly_revenue": monthly_revenue,
            }
        )
    enriched.sort(key=lambda x: x["monthly_revenue"], reverse=True)
    top = enriched[:limit]

    if top:
        avg_revenue = sum(t["monthly_revenue"] for t in top) // len(top)
        avg_sales = sum(t["monthly_sales"] for t in top) // len(top)
        prices = [t["price_sale"] or t["price"] or 0 for t in top]
        avg_price = sum(prices) // len(prices)
    else:
        avg_revenue = avg_sales = avg_price = 0

    competition = _competition_label(len(products))

    return {
        "found_total": len(products),
        "top": top,
        "avg_revenue": avg_revenue,
        "avg_sales": avg_sales,
        "avg_price": avg_price,
        "competition": competition,
    }


def _competition_label(found_total: int) -> str:
    if found_total < 200:
        return "🟢 Низкая"
    if found_total < 1500:
        return "🟡 Средняя"
    return "🔴 Высокая"
