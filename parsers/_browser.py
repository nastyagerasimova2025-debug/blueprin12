"""Headless Chromium с антибот-сессией WB.

WB фильтрует запросы proof-of-work challenge'ом (`x-pow`) и antibot-страницей
`__wbaas/challenges/antibot`. Голый `requests` получает 404/498 и пустое тело.
Решение: один общий браузерный контекст на процесс, который при первом запросе
открывает `wildberries.ru` (там встроенный JS решает challenge и ставит
`x_wbaas_token` cookie), а далее использует `context.request.get(...)` —
такой запрос идёт с куками и UA реального Chromium.
"""
from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Optional

from playwright.async_api import (
    APIResponse,
    Browser,
    BrowserContext,
    Playwright,
    async_playwright,
)

logger = logging.getLogger(__name__)


USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/121.0.0.0 Safari/537.36"
)

WB_HOMEPAGE = "https://www.wildberries.ru/"

# Сессия живёт долго, но не вечно — обновляем cookies раз в N минут.
SESSION_TTL_SECONDS = 30 * 60


class WBBrowserError(RuntimeError):
    """Ошибка инициализации/работы браузера."""


class WBBrowser:
    """Один shared Playwright-контекст на весь процесс бота."""

    def __init__(self) -> None:
        self._pw: Optional[Playwright] = None
        self._browser: Optional[Browser] = None
        self._ctx: Optional[BrowserContext] = None
        self._lock = asyncio.Lock()
        self._session_started_at: float = 0.0
        self._launching = False

    async def start(self) -> None:
        async with self._lock:
            if self._is_session_fresh():
                return
            await self._teardown()
            try:
                self._pw = await async_playwright().start()
                self._browser = await self._pw.chromium.launch(
                    headless=True,
                    args=[
                        "--no-sandbox",
                        "--disable-blink-features=AutomationControlled",
                        "--disable-dev-shm-usage",
                    ],
                )
                self._ctx = await self._browser.new_context(
                    user_agent=USER_AGENT,
                    locale="ru-RU",
                    viewport={"width": 1366, "height": 900},
                    extra_http_headers={
                        "Accept-Language": "ru-RU,ru;q=0.9",
                    },
                )
                await self._warm_up_antibot()
                self._session_started_at = time.monotonic()
                logger.info("WBBrowser session ready")
            except Exception:
                await self._teardown()
                raise

    async def _warm_up_antibot(self) -> None:
        assert self._ctx is not None
        page = await self._ctx.new_page()
        try:
            await page.goto(
                WB_HOMEPAGE, wait_until="domcontentloaded", timeout=45_000
            )
            # Ждём, пока antibot challenge выдаст cookie x_wbaas_token.
            for _ in range(15):
                cookies = await self._ctx.cookies(WB_HOMEPAGE)
                if any(c["name"] == "x_wbaas_token" for c in cookies):
                    break
                await page.wait_for_timeout(1000)
            else:
                logger.warning(
                    "WB antibot didn't set x_wbaas_token in 15s — proceeding anyway"
                )
        finally:
            await page.close()

    def _is_session_fresh(self) -> bool:
        if self._ctx is None:
            return False
        if time.monotonic() - self._session_started_at > SESSION_TTL_SECONDS:
            return False
        return True

    async def fetch_json(self, url: str, *, retry: bool = True) -> Any:
        await self.start()
        assert self._ctx is not None

        try:
            resp: APIResponse = await self._ctx.request.get(url, timeout=30_000)
        except Exception as exc:
            if retry:
                logger.warning("WB request raised %r, refreshing session", exc)
                self._session_started_at = 0
                return await self.fetch_json(url, retry=False)
            raise WBBrowserError(f"WB request failed: {exc}") from exc

        if resp.status in (200,):
            try:
                return await resp.json()
            except Exception as exc:
                raise WBBrowserError(
                    f"WB returned non-JSON for {url}: {exc}"
                ) from exc

        # 404/429/498 — antibot мог протухнуть. Один раз обновим сессию и попробуем снова.
        if retry and resp.status in (404, 429, 403, 498):
            logger.warning(
                "WB %s -> %s, refreshing antibot session", url, resp.status
            )
            self._session_started_at = 0
            return await self.fetch_json(url, retry=False)

        raise WBBrowserError(f"WB request {url} returned status {resp.status}")

    async def close(self) -> None:
        async with self._lock:
            await self._teardown()

    async def _teardown(self) -> None:
        if self._ctx is not None:
            try:
                await self._ctx.close()
            except Exception:  # noqa: BLE001
                pass
            self._ctx = None
        if self._browser is not None:
            try:
                await self._browser.close()
            except Exception:  # noqa: BLE001
                pass
            self._browser = None
        if self._pw is not None:
            try:
                await self._pw.stop()
            except Exception:  # noqa: BLE001
                pass
            self._pw = None
        self._session_started_at = 0


wb_browser = WBBrowser()
