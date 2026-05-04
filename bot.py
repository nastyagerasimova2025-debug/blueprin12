"""Точка входа: запуск aiogram-бота и планировщика."""
from __future__ import annotations

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.enums import ParseMode

from config import config
from database.db import db
from handlers import build_main_router
from parsers import wb_browser
from scheduler.stock_grabber import start_scheduler

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("wildshpion")


async def main() -> None:
    if not config.bot_token:
        logger.error(
            "BOT_TOKEN is empty. Заполни .env (см. .env.example) и перезапусти."
        )
        sys.exit(1)

    await db.connect()
    logger.info("Database ready: %s", config.db_full_path)

    try:
        await wb_browser.start()
        logger.info("WB headless browser session ready")
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "WB headless browser failed to start: %s. /analyze будет отдавать "
            "ошибку, пока WB недоступен. Проверь, что бот запущен с российского IP.",
            exc,
        )

    bot = Bot(
        token=config.bot_token,
        default=DefaultBotProperties(parse_mode=ParseMode.HTML),
    )
    dp = Dispatcher()
    dp.include_router(build_main_router())

    scheduler = start_scheduler()

    try:
        logger.info("ВайлдШпион bot is starting…")
        await bot.delete_webhook(drop_pending_updates=True)
        await dp.start_polling(bot)
    finally:
        scheduler.shutdown(wait=False)
        await wb_browser.close()
        await db.close()
        await bot.session.close()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        logger.info("Bot stopped")
