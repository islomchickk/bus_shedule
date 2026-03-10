"""Точка входа — запуск Telegram-бота."""

import asyncio
import logging
import sys

from aiogram import Bot, Dispatcher

from config import BOT_TOKEN, INITIAL_ROUTES
from db import init_db
from handlers import router
from parser import parse_all_routes

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    stream=sys.stdout,
)
logger = logging.getLogger(__name__)


async def on_startup():
    logger.info("Инициализация БД...")
    await init_db()

    logger.info("Парсинг расписания...")
    await parse_all_routes(INITIAL_ROUTES)
    logger.info("Расписание загружено.")


async def main():
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN не задан! Установите переменную окружения BOT_TOKEN.")
        sys.exit(1)

    await on_startup()

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher()
    dp.include_router(router)

    logger.info("Бот запущен.")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
