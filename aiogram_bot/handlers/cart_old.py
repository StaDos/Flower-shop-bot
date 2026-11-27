"""Кошик та оформлення замовлень"""
from datetime import datetime
from aiogram import Router, types, F
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from utils.db import get_all_products, reduce_stock, add_order
from keyboards import inline as kb
from config import ADMIN_IDS

router = Router()
carts = {}


def load_catalog():
    return get_all_products()


@router.callback_query(F.data.startswith("add_"))
async def add_to_cart(callback: types.CallbackQuery):
    parts = callback.data.split("_")
    _, user_id_str, prod_id = parts
    user_id = int(user_id_str)
    if callback.from_user.id != user_id:
        await callback.answer()
        return

    products = load_catalog()
    prod = next((p for p in products if str(p['id']) == prod_id), None)
    if not prod:
        await callback.answer("Товара не бачу 😢")
        return

    await callback.answer()
    msg = await callback.message.answer(
        f"Залишок: {prod['stock']} шт.\nСкільки одиниць бажаєте придбати? (введіть число)"
    )
    # Зберігаємо контекст — чекаємо відповіді від цього користувача
    router.ctx = getattr(router, 'ctx', {})
    router.ctx[user_id] = {'prod': prod, 'msg_id': msg.message_id}


@router.message(F.text.regexp(r'^\d+$'))
async def process_quantity(message: types.Message):
    user_id = message.from_user.id
    ctx = getattr(router, 'ctx', {})
    if user_id not in ctx:
        return  # Не в процесі додавання в кошик — пропускаємо

    prod = ctx[user_id]['prod']
    qty = int(message.text)

    if user_id not in carts:
        carts[user_id] = {}

    if qty <= 0:
        await message.reply("Мінімум 1 товар")
        return

    if qty > prod['stock']:
        markup = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="Ввести іншу кількість", callback_data=f"retry_qty_{prod['id']}"),
             InlineKeyboardButton(text="До каталогу", callback_data="catalog")],
            [InlineKeyboardButton(text="Написати адміну", callback_data="ask_mi"),
             InlineKeyboardButton(text="Назад до каналу", url="https://t.me/kvitucha_mriya_info")]
        ])
        await message.reply(
            f"На складі тільки {prod['stock']} шт.\nВведіть менше або зачекайте поповнення.",
            reply_markup=markup
        )
        return

    current_qty = carts[user_id].get(prod['id'], 0)
    carts[user_id][prod['id']] = current_qty + qty
    total = qty * prod['price']
    msg_text = f"✅ Додано {qty} шт. «{prod['name']}» = {total:.0f} грн"
    if current_qty > 0:
        msg_text += f"\n(Всього цього товару в кошику: {current_qty + qty} шт.)"

    await message.reply(msg_text + "\n\nВаш вибір:", reply_markup=kb.after_cart())
    del ctx[user_id]


@router.callback_query(F.data.startswith("retry_qty_"))
async def retry_quantity(callback: types.CallbackQuery):
    prod_id = callback.data.split("_")[2]
    products = load_catalog()
    prod = next((p for p in products if str(p['id']) == prod_id), None)
    if not prod:
        await callback.answer("Товар не знайдено 😢")
        return
    user_id = callback.from_user.id
    router.ctx = getattr(router, 'ctx', {})
    router.ctx[user_id] = {'prod': prod, 'msg_id': callback.message.message_id}
    await callback.message.answer(
        f"Залишок: {prod['stock']} шт.\nСкільки одиниць бажаєте придбати? (введіть число)"
    )
    await callback.answer("Вводьте нову кількість")


async def show_cart_message(message: types.Message):
    """Показати кошик з текстового повідомлення (reply-клавіатура)"""
    user_id = message.from_user.id
    if user_id not in carts or not carts[user_id]:
        await message.answer("Ваш кошик порожній 🗑")
        return
    products = load_catalog()
    text = "🛒 Ваш кошик:\n\n"
    total = 0
    for pid, qty in carts[user_id].items():
        prod = next((p for p in products if p['id'] == pid), None)
        if prod:
            subtotal = qty * prod['price']
            text += f"▪️ {prod['name']} × {qty} шт = {subtotal:.0f} грн\n"
            total += subtotal
    text += f"\nРазом: {total:.0f} грн"
    await message.answer(text, reply_markup=kb.cart(user_id))


@router.callback_query(F.data == "show_cart")
async def show_cart(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    await callback.answer()
    if user_id not in carts or not carts[user_id]:
        await callback.message.answer("Ваш кошик порожній 🗑")
        return
    products = load_catalog()
    text = "🛒 Ваш кошик:\n\n"
    total = 0
    for pid, qty in carts[user_id].items():
        prod = next((p for p in products if p['id'] == pid), None)
        if prod:
            subtotal = qty * prod['price']
            text += f"▪️ {prod['name']} × {qty} шт = {subtotal:.0f} грн\n"
            total += subtotal
    text += f"\nРазом: {total:.0f} грн"
    await callback.message.answer(text, reply_markup=kb.cart(user_id))


@router.callback_query(F.data == "clear_cart")
async def clear_cart(callback: types.CallbackQuery):
    user_id = callback.from_user.id
    if user_id in carts:
        carts[user_id] = {}
    await callback.answer("Кошик успішно очищено! 🗑")
    try:
        await callback.message.edit_text(
            "Ваш кошик порожній 🗑",
            reply_markup=InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(text="Каталог 🛍", callback_data="catalog")],
                [InlineKeyboardButton(text="До меню 🔙", callback_data="back")]
            ])
        )
    except Exception:
        pass


@router.callback_query(F.data.startswith("checkout_"))
async def checkout(callback: types.CallbackQuery):
    bot = callback.bot  # в aiogram 3.x беремо bot через callback
    user_id = int(callback.data.split("_")[1])
    if callback.from_user.id != user_id:
        await callback.answer()
        return
    if user_id not in carts or not carts[user_id]:
        await callback.answer("Кошик порожній!", show_alert=True)
        return

    await callback.answer("Замовлення обробляється... ⏳")
    user = callback.from_user
    username = user.username or "без_ника"
    products = load_catalog()

    admin_text = (
        f"🚨 Нове замовлення від @{username} (id: {user_id})\n"
        f"Посилання: tg://user?id={user_id}\n\n"
    )
    total = 0
    for pid, qty in carts[user_id].items():
        prod = next((p for p in products if p['id'] == pid), None)
        if prod:
            subtotal = qty * prod['price']
            admin_text += f"{prod['name']} × {qty} шт = {subtotal:.0f} грн\n"
            total += subtotal
    admin_text += (
        f"\nВсього: {total:.0f} грн\n"
        f"Дата: {datetime.now().strftime('%Y-%m-%d %H:%M')}"
    )

    # Зберегти замовлення в БД
    items_for_db = "\n".join(
        [f"{p['name']} × {qty} шт = {p['price']*qty:.0f} грн"
         for pid, qty in carts[user_id].items()
         if (p := next((pp for pp in products if pp['id'] == pid), None))]
    )
    add_order(user_id, username, items_for_db, total)

    # Оновлення залишків у БД
    for pid, ordered_qty in carts[user_id].items():
        try:
            reduce_stock(pid, ordered_qty)
        except Exception as e:
            print(f"Помилка оновлення залишку для {pid}: {e}")

    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(admin_id, admin_text)
        except Exception:
            pass

    await callback.message.answer(
        "✅ Замовлення відправлено! Дякуємо!\n"
        "Ми зв'яжемося з вами найближчим часом для уточнення деталей 🌹",
        reply_markup=kb.after_checkout()
    )
    # Пропозиція залишити відгук
    await bot.send_message(
        user_id,
        "Бажаєте отримати знижку на наступну покупку? 🌸\n"
        "Залиште короткий відгук про наш магазин та отримайте промокод на 10%!",
        reply_markup=kb.promo()
    )
    carts[user_id] = {}
