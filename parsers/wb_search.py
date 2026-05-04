"""Поиск товаров на Wildberries по запросу/категории.

С 2026 г. `search.wb.ru/.../search` для общих запросов отдаёт не сами товары,
а `shardKey` + `query` пресета (например `presets/bucket_11622`), и реальные
карточки нужно тянуть с `catalog.wb.ru/catalog/{shardKey}/v8/catalog?{query}`.
Поддерживаем оба формата ответа.
"""
from __future__ import annotations

import logging
import urllib.parse
from typing import Any

from ._browser import WBBrowserError, wb_browser
from .wb_api import WBApiError, _extract_product

logger = logging.getLogger(__name__)

SEARCH_URL = (
    "https://search.wb.ru/exactmatch/ru/common/v8/search"
    "?TestGroup=no_test&TestID=no_test&appType=1&curr=rub&dest=-1257786"
    "&query={query}&resultset=catalog&sort=popular&spp=30&suppressSpellcheck=false"
)

CATALOG_URL = (
    "https://catalog.wb.ru/catalog/{shard}/v8/catalog"
    "?appType=1&curr=rub&dest=-1257786&sort=popular&spp=30&{query}"
)


def _products_from_payload(payload: dict[str, Any]) -> list[dict[str, Any]]:
    if not isinstance(payload, dict):
        return []
    products = (payload.get("data") or {}).get("products")
    if products is None:
        # Старый плоский формат на некоторых эндпоинтах.
        products = payload.get("products")
    return products or []


async def search_by_query(query: str, limit: int = 50) -> list[dict[str, Any]]:
    """Возвращает первые `limit` товаров по запросу."""
    encoded = urllib.parse.quote(query, safe="")
    search_url = SEARCH_URL.format(query=encoded)

    try:
        payload = await wb_browser.fetch_json(search_url)
    except WBBrowserError as exc:
        raise WBApiError(f"WB search failed: {exc}") from exc

    if not isinstance(payload, dict):
        raise WBApiError("WB search returned unexpected payload shape")

    products = _products_from_payload(payload)
    if products:
        return [_extract_product(p) for p in products[:limit]]

    # Получили redirect на пресет: тянем catalog по shardKey.
    shard = payload.get("shardKey")
    sub_query = payload.get("query")
    if shard and sub_query:
        catalog_url = CATALOG_URL.format(shard=shard, query=sub_query)
        try:
            cat_payload = await wb_browser.fetch_json(catalog_url)
        except WBBrowserError as exc:
            raise WBApiError(f"WB catalog failed: {exc}") from exc
        cat_products = _products_from_payload(cat_payload)
        return [_extract_product(p) for p in cat_products[:limit]]

    return []
