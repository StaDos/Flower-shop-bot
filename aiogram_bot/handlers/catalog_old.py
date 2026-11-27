"""Каталог у боті: кнопка-фільтр «Увесь каталог», тематичні папки та карусель товарів.

Важливо: «Увесь каталог» — це НЕ папка, а фільтр «показати все».
Товари в неї не кладемо, тому в БД вона не зберігається.
"""
import os
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile, InputMediaPhoto
from utils.db import get_all_products, get_categories
from utils.colors import format_colors

router = Router()

# Стан каруселі на користувача: {"products": [...], "index": 0, "category": ""}
carousel_state = {}

# Службове значення фільтра «показати все»
ALL_CATALOG = "__all__"


def _filter_products(category: str | None):
    """Повертає товари за фільтром. None/ALL_CATALOG -> усі товари."""
    products = get_all_products()
    if not category or category == ALL_CATALOG:
        return products
    return [p for p in products if (p.get("category") or "") == category]


def build_catalog_keyboard() -> InlineKeyboardMarkup:
    """Клавіатура входу в каталог: «Увесь каталог» + по кнопці на кожну папку."""
    rows = [[InlineKeyboardButton(text="📚 Увесь каталог", callback_data="cat_all")]]
    for cat in get_categories():
        rows.append([InlineKeyboardButton(text=f"📁 {cat}", callback_data=f"cat_{cat[:40]}")])
    rows.append([InlineKeyboardButton(text="До меню", callback_data="back")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_product_markup(user_id: int, products: list, index: int, category: str | None):
    """Кнопки під товаром: гортання, кошик, повернення до папок."""
    return InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="попер", callback_data=f"prev_{user_id}"),
            InlineKeyboardButton(text=f"{index + 1}/{len(products)}", callback_data="noop"),
            InlineKeyboardButton(text="слід", callback_data=f"next_{user_id}")
        ],
        [InlineKeyboardButton(text="Додати до кошика 🛒", callback_data=f"add_{user_id}_{products[index]['id']}")],
        [InlineKeyboardButton(text="📁 До папок", callback_data="catalog")],
        [InlineKeyboardButton(text="До меню", callback_data="back")]
    ])


def _product_caption(prod: dict) -> str:
    """Підпис під фото товару: назва, папка, кольори, опис, ціна."""
    lines = [f"🌹 <b>{prod['name']}</b>"]
    if prod.get("category"):
        lines.append(f"📁 {prod['category']}")
    colors = format_colors(prod.get("colors"))
    if colors:
        lines.append(f"🎨 Кольори: {colors}")
    lines.append("")
    lines.append(prod.get("description") or "")
    lines.append("")
    lines.append(f"💰 {prod['price']:.0f} грн")
    lines.append(f"Залишок: {prod['stock']} шт.")
    return "\n".join(lines)


async def show_product(user_id: int, chat_id: int, message_id: int | None, bot,
                       category: str | None = None):
    """Показує поточний товар каруселі з урахуванням фільтра папки."""
    products = _filter_products(category)
    if not products:
        text = "У цій папці поки немає товарів 😢"
        if message_id:
            await bot.edit_message_text(text, chat_id=chat_id, message_id=message_id,
                                        reply_markup=build_catalog_keyboard())
        else:
            await bot.send_message(chat_id, text, reply_markup=build_catalog_keyboard())
        return

    state = carousel_state.setdefault(user_id, {"products": [], "index": 0, "category": None})
    # Якщо набір товарів змінився (інша папка) — скидаємо позицію
    if state.get("category") != category or state.get("products") != [p["id"] for p in products]:
        state["products"] = [p["id"] for p in products]
        state["category"] = category
        state["index"] = 0

    idx = state["index"] % len(products)
    state["index"] = idx

    prod = products[idx]
    caption = _product_caption(prod)
    markup = build_product_markup(user_id, products, idx, category)

    if prod.get("image_url"):
        img_path = os.path.join("frontend", prod["image_url"].lstrip("/"))
        if os.path.isfile(img_path):
            try:
                if message_id:
                    await bot.edit_message_media(
                        media=InputMediaPhoto(media=FSInputFile(img_path), caption=caption, parse_mode="HTML"),
                        chat_id=chat_id, message_id=message_id, reply_markup=markup
                    )
                else:
                    await bot.send_photo(chat_id, FSInputFile(img_path), caption=caption,
                                         parse_mode="HTML", reply_markup=markup)
                return
            except Exception:
                pass  # напр. фото не змінилось — тоді просто редагуємо текст
    if message_id:
        await bot.edit_message_text(caption, chat_id=chat_id, message_id=message_id,
                                    reply_markup=markup, parse_mode="HTML")
    else:
        await bot.send_message(chat_id, caption, reply_markup=markup, parse_mode="HTML")


@router.callback_query(F.data == "catalog")
async def show_catalog(callback: types.CallbackQuery):
    """Вхід у каталог: показуємо список папок + «Увесь каталог»."""
    if not get_all_products():
        await callback.message.answer("Каталог порожній... Очікуємо 😭")
        await callback.answer()
        return
    text = "📔 Обери папку або переглянь увесь каталог:"
    try:
        await callback.message.edit_text(text, reply_markup=build_catalog_keyboard())
    except Exception:
        await callback.message.answer(text, reply_markup=build_catalog_keyboard())
    await callback.answer()


@router.callback_query(F.data == "cat_all")
async def show_all_products(callback: types.CallbackQuery):
    """Кнопка-фільтр «Увесь каталог» — показує всі товари."""
    carousel_state[callback.from_user.id] = {"products": [], "index": 0, "category": ALL_CATALOG}
    await show_product(callback.from_user.id, callback.message.chat.id,
                       callback.message.message_id, callback.bot, ALL_CATALOG)
    await callback.answer()


@router.callback_query(F.data.startswith("cat_"))
async def show_category(callback: types.CallbackQuery):
    """Показ товарів конкретної папки."""
    category = callback.data[len("cat_"):]
    carousel_state[callback.from_user.id] = {"products": [], "index": 0, "category": category}
    await show_product(callback.from_user.id, callback.message.chat.id,
                       callback.message.message_id, callback.bot, category)
    await callback.answer()


@router.callback_query(F.data.startswith("prev_"))
async def prev_product(callback: types.CallbackQuery):
    user_id = int(callback.data.split("_")[1])
    if callback.from_user.id != user_id:
        await callback.answer("Не твоя карусель 😏")
        return
    state = carousel_state.setdefault(user_id, {"products": [], "index": 0, "category": None})
    state["index"] -= 1
    await show_product(user_id, callback.message.chat.id, callback.message.message_id,
                       callback.bot, state.get("category"))
    await callback.answer()


@router.callback_query(F.data.startswith("next_"))
async def next_product(callback: types.CallbackQuery):
    user_id = int(callback.data.split("_")[1])
    if callback.from_user.id != user_id:
        await callback.answer("Не твоя карусель 😏")
        return
    state = carousel_state.setdefault(user_id, {"products": [], "index": 0, "category": None})
    state["index"] += 1
    await show_product(user_id, callback.message.chat.id, callback.message.message_id,
                       callback.bot, state.get("category"))
    await callback.answer()


@router.callback_query(F.data == "noop")
async def noop(callback: types.CallbackQuery):
    await callback.answer()
