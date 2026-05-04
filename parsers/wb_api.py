"""Запросы к открытому API Wildberries: карточки товаров и остатки."""
from __future__ import annotations

import asyncio
import logging
from typing import Any, Iterable, Optional

import requests

logger = logging.getLogger(__name__)

CARD_URL = (
    "https://card.wb.ru/cards/v1/detail"
    "?appType=1&curr=rub&dest=-1257786&spp=30&nm={articles}"
)

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/121.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
    "Accept-Language": "ru-RU,ru;q=0.9",
}

REQUEST_TIMEOUT = 10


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


def _fetch_sync(articles: Iterable[str]) -> list[dict[str, Any]]:
    ids = ";".join(str(a) for a in articles)
    if not ids:
        return []
    url = CARD_URL.format(articles=ids)
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
    except requests.RequestException as exc:
        raise WBApiError(f"WB API request failed: {exc}") from exc

    if resp.status_code != 200:
        raise WBApiError(f"WB API status {resp.status_code}")

    try:
        payload = resp.json()
    except ValueError as exc:
        raise WBApiError("WB API returned non-JSON response") from exc

    products = (payload.get("data") or {}).get("products") or []
    return [_extract_product(p) for p in products]


async def fetch_products(articles: Iterable[str]) -> list[dict[str, Any]]:
    """Асинхронная обёртка над синхронным requests.get."""
    return await asyncio.to_thread(_fetch_sync, list(articles))


async def fetch_product(article: str) -> Optional[dict[str, Any]]:
    products = await fetch_products([article])
    if not products:
        return None
    return products[0]
