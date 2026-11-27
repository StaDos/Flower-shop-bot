from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton

def main_menu():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Каталог 📔/ Зробити замовлення ✅", callback_data="catalog")],
        [
            InlineKeyboardButton(text="Читати відгуки 📖", callback_data="read_reviews"),
            InlineKeyboardButton(text="Залишити відгук 📝", callback_data="feedback_intro")
        ],
        [
            InlineKeyboardButton(text="Доставка / оплата 💳", callback_data="delivery"),
            InlineKeyboardButton(text="Запитати у адміна", callback_data="ask_mi"),
            InlineKeyboardButton(text="Запитати у ШІ 🤖", callback_data="ask_ai")
        ],
        [InlineKeyboardButton(text="Назад до каналу", url="https://t.me/kvitucha_mriya_info")]
    ])

def delivery():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Зробити замовлення", callback_data="catalog")],
        [InlineKeyboardButton(text="Запитати у адміна", callback_data="ask_mi")],
        [InlineKeyboardButton(text="До меню", callback_data="back")],
        [InlineKeyboardButton(text="Назад до каналу", url="https://t.me/kvitucha_mriya_info")]
    ])

def ask_mi():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Задати питання", url="https://t.me/Shdow_Key")],
        [InlineKeyboardButton(text="До меню", callback_data="back")],
        [InlineKeyboardButton(text="Назад до каналу", url="https://t.me/kvitucha_mriya_info")],
        [InlineKeyboardButton(text="Каталог", callback_data="catalog")]
    ])

def after_cart():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Продовжити покупки 🛍", callback_data="catalog")],
        [InlineKeyboardButton(text="Оформити замовлення 🛒", callback_data="show_cart")],
        [InlineKeyboardButton(text="До меню 🔙", callback_data="back")],
        [InlineKeyboardButton(text="Назад до каналу", url="https://t.me/kvitucha_mriya_info")]
    ])

def cart(user_id: int):
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Оформити замовлення 🚀", callback_data=f"checkout_{user_id}")],
        [InlineKeyboardButton(text="Очистити кошик 🗑", callback_data="clear_cart")],
        [InlineKeyboardButton(text="До меню", callback_data="back")],
        [InlineKeyboardButton(text="Назад до каналу", url="https://t.me/kvitucha_mriya_info")]
    ])

def after_checkout():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Запитати у адміна", callback_data="ask_mi")],
        [InlineKeyboardButton(text="Каталог", callback_data="catalog")],
        [InlineKeyboardButton(text="До меню", callback_data="back")],
        [InlineKeyboardButton(text="Назад до каналу", url="https://t.me/kvitucha_mriya_info")]
    ])

def promo():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Залишити відгук 📝", callback_data="feedback_intro")]
    ])

def feedback_intro():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Читати відгуки 📖", callback_data="read_reviews")],
        [InlineKeyboardButton(text="Написати ✍️", callback_data="write_feedback")],
        [InlineKeyboardButton(text="До меню 🔙", callback_data="back")]
    ])
