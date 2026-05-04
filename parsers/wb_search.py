"""Поиск товаров на Wildberries по запросу/категории."""
from __future__ import annotations

import asyncio
import logging
from typing import Any

import requests

from .wb_api import HEADERS, REQUEST_TIMEOUT, WBApiError, _extract_product

logger = logging.getLogger(__name__)

SEARCH_URL = (
    "https://search.wb.ru/exactmatch/ru/common/v4/search"
    "?TestGroup=no_test&TestID=no_test&appType=1&curr=rub&dest=-1257786"
    "&query={query}&resultset=catalog&sort=popular&spp=30&suppressSpellcheck=false"
)


def _search_sync(query: str, limit: int) -> list[dict[str, Any]]:
    url = SEARCH_URL.format(query=requests.utils.quote(query))
    try:
        resp = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
    except requests.RequestException as exc:
        raise WBApiError(f"WB search request failed: {exc}") from exc

    if resp.status_code != 200:
        raise WBApiError(f"WB search status {resp.status_code}")

    try:
        payload = resp.json()
    except ValueError as exc:
        raise WBApiError("WB search returned non-JSON response") from exc

    products = (payload.get("data") or {}).get("products") or []
    extracted = [_extract_product(p) for p in products]
    return extracted[:limit]


async def search_by_query(
    query: str, limit: int = 50
) -> list[dict[str, Any]]:
    """Возвращает первые `limit` товаров по запросу."""
    return await asyncio.to_thread(_search_sync, query, limit)
