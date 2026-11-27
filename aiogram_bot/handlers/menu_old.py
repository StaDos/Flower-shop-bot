"""Меню бота — reply-клавіатура (8 кнопок) + обробка кнопок з reply-клавіатури"""
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.filters import Command
from keyboards import inline as kb
from keyboards.reply import main_reply

router = Router()


@router.message(Command("start"))
@router.message(Command("menu"))
@router.message(F.text.in_([
    "📔 Каталог", "🛒 Кошик", "📖 Відгуки", "💳 Доставка",
    "🤖 Запитати у ШІ", "👤 Запитати у адміна",
    "📋 Мої замовлення", "🏵 До каналу"
]))
async def handle_menu(message: types.Message):
    text = message.text.strip() if message.text else ""

    if text in ["/start", "/menu"]:
        await message.answer("Обери розділ:", reply_markup=kb.main_menu())
        await message.answer("⚡️ Меню швидкого доступу:", reply_markup=main_reply())
        return
    elif text == "📔 Каталог":
        from handlers.catalog import build_catalog_keyboard
        from utils.db import get_all_products
        products = get_all_products()
        if not products:
            await message.answer("Каталог порожній... Очікуємо 😭")
            return
        await message.answer(
            "📔 Обери папку або переглянь увесь каталог:",
            reply_markup=build_catalog_keyboard()
        )
        return
    elif text == "🛒 Кошик":
        from handlers.cart import show_cart_message
        await show_cart_message(message)
        return
    elif text == "📖 Відгуки":
        await message.answer("Оберіть дію з відгуками:", reply_markup=kb.feedback_intro())
        return
    elif text == "💳 Доставка":
        await show_delivery_message(message)
        return
    elif text == "🤖 Запитати у ШІ":
        from handlers.ai_chat import ai_chat_active
        ai_chat_active[message.from_user.id] = True
        await message.answer("Задавайте питання по квітам, ШІ дасть відповіді:")
        return
    elif text == "📋 Мої замовлення":
        from utils.db import get_user_orders
        orders = get_user_orders(message.from_user.id, limit=10)
        if not orders:
            await message.answer("У вас поки немає замовлень 🗒")
            return
        for o in orders:
            await message.answer(
                f"🆔 Замовлення #{o['id']}\n"
                f"📅 {o['created_at']}\n"
                f"📦 {o['items']}\n"
                f"💰 Разом: {o['total']:.0f} грн\n"
                f"📌 Статус: {o['status']}"
            )
        return
    elif text == "🏵 До каналу":
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Перейти до каналу 🌸", url="https://t.me/kvitucha_mriya_info")]
        ])
        await message.answer("Наш канал 👇", reply_markup=markup)
        return
    elif text == "👤 Запитати у адміна":
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Написати адміну 👤", url="tg://user?id=7504177685")]
        ])
        await message.answer("Напишіть адміну в особисті повідомлення 👇", reply_markup=markup)
        return


async def show_delivery_message(message: types.Message):
    text = (
        "🚚 <b>ДОСТАВКА:</b>\n"
        "- Кропивницький: самовивіз або по домовленності 👉 @Shdow_Key\n"
        "- Інші міста: Нова Пошта / Укрпошта\n"
        "\n"
        "💳 <b>ОПЛАТА:</b>\n"
        "- Готівкою або на карту по Кропивницькому\n"
        "- Повна передоплата на Mono/Privat Bank при відправленні"
    )
    await message.answer(text, parse_mode='HTML')
    await message.answer("Ваша дія:", reply_markup=kb.delivery())


@router.callback_query(F.data == "back")
async def back_to_menu(callback: types.CallbackQuery):
    try:
        await callback.message.edit_text("Обери розділ:", reply_markup=kb.main_menu())
    except Exception:
        await callback.message.answer("Обери розділ:", reply_markup=kb.main_menu())
    await callback.answer()


@router.callback_query(F.data == "delivery")
async def delivery_info(callback: types.CallbackQuery):
    text = (
        "🚚 <b>ДОСТАВКА:</b>\n"
        "- Кропивницький: самовивіз або по домовленності 👉 @Shdow_Key\n"
        "- Інші міста: Нова Пошта / Укрпошта\n"
        "\n"
        "💳 <b>ОПЛАТА:</b>\n"
        "- Готівкою або на карту по Кропивницькому\n"
        "- Повна передоплата на Mono/Privat Bank при відправленні"
    )
    await callback.message.answer(text, parse_mode='HTML')
    await callback.message.edit_text("Ваша дія:", reply_markup=kb.delivery())
    await callback.answer()


@router.callback_query(F.data == "ask_mi")
async def ask_mi(callback: types.CallbackQuery):
    await callback.message.edit_text("Ваша дія:", reply_markup=kb.ask_mi())
    await callback.answer()
