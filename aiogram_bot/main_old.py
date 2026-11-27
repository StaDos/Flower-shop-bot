"""Квітуча Мрія — Telegram бот на aiogram 3.x
Головний файл запуску
"""
import asyncio
import logging
import os

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import MAIN_BOT_TOKEN

# Ініціалізація БД (створює таблиці, якщо немає)
from utils.db import init_db
init_db()

# Імпорт роутерів із хендлерів
from handlers.menu import router as menu_router
from handlers.catalog import router as catalog_router
from handlers.cart import router as cart_router
from handlers.admin import router as admin_router
from handlers.reviews import router as reviews_router
from handlers.ai_chat import router as ai_chat_router


async def on_startup(bot: Bot):
    """Повідомлення при старті бота."""
    me = await bot.get_me()
    print(f"🤖 Бот @{me.username} запущено!")


async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
    )

    bot = Bot(token=MAIN_BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    # Підключаємо роутери
    # ВАЖЛИВО: порядок має значення! Більш специфічні — першими
    dp.include_router(admin_router)      # /add, /delete, /toggle etc.
    dp.include_router(cart_router)        # add_, checkout_, show_cart etc.
    dp.include_router(catalog_router)     # catalog, prev_, next_
    dp.include_router(reviews_router)     # feedback, appr_, rej_
    dp.include_router(ai_chat_router)     # ask_ai + F.text (з фільтром)
    dp.include_router(menu_router)        # /start, /menu, back, reply-клавіатура

    # Старт
    dp.startup.register(on_startup)
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
