"""Парсеры открытого API Wildberries."""
from .wb_api import WBApiError, fetch_product, fetch_products
from .wb_search import search_by_query

__all__ = [
    "WBApiError",
    "fetch_product",
    "fetch_products",
    "search_by_query",
]
