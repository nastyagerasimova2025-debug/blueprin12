"""Парсеры открытого API Wildberries."""
from ._browser import WBBrowserError, wb_browser
from .wb_api import WBApiError, fetch_product, fetch_products
from .wb_search import search_by_query

__all__ = [
    "WBApiError",
    "WBBrowserError",
    "fetch_product",
    "fetch_products",
    "search_by_query",
    "wb_browser",
]
