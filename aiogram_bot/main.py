"""Квітуча Мрія — Telegram бот на aiogram 3.x
Головний файл запуску
"""
import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import MAIN_BOT_TOKEN

# Ініціалізація БД (створює таблиці, якщо немає)
from utils.db import init_db
init_db()

# Імпорт роутерів
from handlers.menu import router as menu_router
from handlers.admin import router as admin_router


async def on_startup(bot: Bot):
    me = await bot.get_me()
    print(f"🤖 Бот @{me.username} запущено!")


async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )

    bot = Bot(token=MAIN_BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    # Залишаємо тільки адмінку та меню
    dp.include_router(admin_router)
    dp.include_router(menu_router)

    dp.startup.register(on_startup)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
