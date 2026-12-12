"""Меню бота: вітання, перехід на сайт, контакти, зв'язок з адміном."""
from aiogram import Router, types, F
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, WebAppInfo
from aiogram.enums import ParseMode

from config import MAIN_BOT_TOKEN

router = Router()

# URL веб-додатку (заміни на свій після деплою)
WEBAPP_URL = "https://77.216.135.133.nip.io"  # <-- ЗАМІНИ

# Посилання на канал
CHANNEL_URL = "https://t.me/kvitucha_mriya_info"  # <-- ЗАМІНИ

# Телефон та контакт адміна
PHONE = "+380668119974"
ADMIN_USERNAME = "Shdow_Key"  # без @


@router.message(CommandStart())
async def cmd_start(message: types.Message):
    """Вітальне повідомлення з кнопками."""
    user_name = message.from_user.first_name or "друже"

    text = (
        f"👋 Вітаємо, <b>{user_name}</b>!\n\n"
        "Ви завітали до <b>«Квітуча Мрія»</b> — місця, де квіти дарують радість. 🌸\n\n"
        "Ми вирощуємо та збираємо квіти з любов'ю, щоб ви могли обрати "
        "найкраще для себе чи в подарунок.\n\n"
        "🌿 <b>Що ви можете зробити тут:</b>\n"
        "• Відкрити наш магазин та обрати квіти\n"
        "• Зв'язатися з нами\n"
        f"📞 <b>Телефон:</b> {PHONE}\n"
        f"✉️ <b>Адмін:</b> @{ADMIN_USERNAME}\n\n"
        "• Дізнатися більше про нас\n\n"
        "Натисніть кнопку нижче, щоб перейти до магазину 👇"
    )

    keyboard = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(
            text="🌸 Відкрити магазин",
            web_app=WebAppInfo(url=WEBAPP_URL)
        )],
        [
            InlineKeyboardButton(text="📢 Наш канал", url=CHANNEL_URL)],
        [InlineKeyboardButton(
            text="✉️ Написати адміну",
            url=f"https://t.me/{ADMIN_USERNAME}"
        )],
    ])

    await message.answer(text, reply_markup=keyboard, parse_mode=ParseMode.HTML)


@router.message(F.text == "/menu")
async def cmd_menu(message: types.Message):
    """Повторно показати меню (для зручності)."""
    await cmd_start(message)


@router.message()
async def handle_any_message(message: types.Message):
    """Якщо користувач пише щось інше — ввічливо направляємо."""
    await message.answer(
        "Я поки що вмію тільки відкривати магазин 🌸\n"
        "Натисніть /start, щоб почати."
    )
