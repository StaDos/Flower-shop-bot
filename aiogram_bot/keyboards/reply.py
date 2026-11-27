from aiogram.types import ReplyKeyboardMarkup, KeyboardButton

def main_reply() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[
            [
                KeyboardButton(text="📔 Каталог"),
                KeyboardButton(text="🛒 Кошик")
            ],
            [
                KeyboardButton(text="📋 Мої замовлення"),
                KeyboardButton(text="📖 Відгуки")
            ],
            [
                KeyboardButton(text="💳 Доставка"),
                KeyboardButton(text="🤖 Запитати у ШІ")
            ],
            [
                KeyboardButton(text="👤 Запитати у адміна"),
                KeyboardButton(text="🏵 До каналу")
            ]
        ],
        resize_keyboard=True,
        input_field_placeholder="Оберіть дію..."
    )
