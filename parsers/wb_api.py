"""Запросы к открытому API Wildberries: карточки товаров и остатки.

С 2026 г. WB защищает свой API antibot challenge'ом и proof-of-work, поэтому
прямые запросы `requests`-ом не работают. Используем общий headless Chromium
(см. `parsers._browser`) — он один раз решает challenge и далее переиспользует
антибот-cookies для всех `context.request.get(...)` вызовов.
"""
from __future__ import annotations

import logging
from typing import Any, Iterable, Optional

from ._browser import WBBrowserError, wb_browser

logger = logging.getLogger(__name__)

CARD_URL = (
    "https://card.wb.ru/cards/v1/detail"
    "?appType=1&curr=rub&dest=-1257786&spp=30&nm={articles}"
)


class WBApiError(RuntimeError):
    """Любая ошибка при работе с WB API."""


def _kopecks_to_rub(value: Optional[int]) -> Optional[int]:
    """WB иногда отдаёт цены в копейках. Нормализуем в рубли."""
    if value is None:
        return None
    if value > 100_000_000:
        return value // 100
    if value > 200_000:
        return value // 100
    return value


def _extract_product(item: dict[str, Any]) -> dict[str, Any]:
    """Достаём из карточки товара плоский dict с нужными полями."""
    article = str(item.get("id"))
    name = item.get("name") or ""
    seller = item.get("brand") or item.get("supplier") or ""
    category = item.get("subjectName") or item.get("subject") or ""
    rating = item.get("reviewRating") or item.get("rating")
    reviews_count = item.get("feedbacks") or 0

    raw_price = item.get("priceU")
    raw_price_sale = item.get("salePriceU") or item.get("priceU")
    sale_percent = item.get("sale") or 0

    # Новый формат WB иногда кладёт цены в sizes[0].price.
    if raw_price is None:
        sizes = item.get("sizes") or ()
        if sizes:
            price_obj = sizes[0].get("price") or {}
            raw_price = price_obj.get("basic") or price_obj.get("product")
            raw_price_sale = (
                price_obj.get("product")
                or price_obj.get("total")
                or raw_price
            )

    price = _kopecks_to_rub(raw_price)
    price_sale = _kopecks_to_rub(raw_price_sale)

    stock_total = 0
    for size in item.get("sizes") or ():
        for stock in size.get("stocks") or ():
            qty = stock.get("qty")
            if isinstance(qty, int):
                stock_total += qty

    return {
        "article": article,
        "product_name": name,
        "seller_name": seller,
        "category": category,
        "rating": float(rating) if rating is not None else None,
        "reviews_count": int(reviews_count) if reviews_count else 0,
        "price": int(price) if price is not None else None,
        "price_sale": int(price_sale) if price_sale is not None else None,
        "sale_percent": int(sale_percent) if sale_percent else 0,
        "stock_total": stock_total,
    }


async def fetch_products(articles: Iterable[str]) -> list[dict[str, Any]]:
    """Возвращает список товаров (плоский dict) по их артикулам."""
    ids = ";".join(str(a) for a in articles)
    if not ids:
        return []
    url = CARD_URL.format(articles=ids)
    try:
        payload = await wb_browser.fetch_json(url)
    except WBBrowserError as exc:
        raise WBApiError(str(exc)) from exc

    if not isinstance(payload, dict):
        raise WBApiError("WB API returned unexpected payload shape")

    products = (payload.get("data") or {}).get("products") or []
    return [_extract_product(p) for p in products]


async def fetch_product(article: str) -> Optional[dict[str, Any]]:
    products = await fetch_products([article])
    if not products:
        return None
    return products[0]
