import requests
from aiogram import Router, types, F
from aiogram.filters import Filter
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from config import API_KEY_LLM
from utils.db import get_all_products
from utils.colors import detect_colors_in_text, format_colors

router = Router()

# Словник, хто зараз у режимі ШІ-чату
ai_chat_active = {}

# URL та модель DeepSeek
DEEPSEEK_URL = "https://api.deepseek.com/v1/chat/completions"
DEEPSEEK_MODEL = "deepseek-chat"


class AiChatActiveFilter(Filter):
    """Фільтр: пропускає тільки якщо користувач активував ШІ-чат."""
    async def __call__(self, message: types.Message) -> bool:
        return ai_chat_active.get(message.from_user.id, False)


def build_catalog_context() -> str:
    """Формує текстовий опис каталогу для ШІ: папка + кольори кожного товару.

    Саме завдяки цьому помічник може відповідати на запити
    «є щось рожеве?», «що є в папці Айстра?» тощо.
    """
    products = get_all_products()
    if not products:
        return "Каталог наразі порожній."
    lines = []
    for p in products:
        parts = [f"- {p['name']}"]
        if p.get("category"):
            parts.append(f"папка: {p['category']}")
        colors = format_colors(p.get("colors"))
        if colors:
            parts.append(f"кольори: {colors}")
        parts.append(f"ціна: {p['price']:.0f} грн")
        parts.append(f"в наявності: {p['stock']} шт.")
        lines.append(" | ".join(parts))
    return "\n".join(lines)


def ask_deepseek(question: str) -> str:
    headers = {
        "Authorization": f"Bearer {API_KEY_LLM}",
        "Content-Type": "application/json"
    }
    catalog = build_catalog_context()
    # Підказка моделі, які кольори згадав клієнт (для точнішого пошуку)
    mentioned = detect_colors_in_text(question)
    color_hint = (
        f"\nКлієнт згадав кольори: {', '.join(mentioned)}. "
        "Шукай серед товарів саме ці кольори."
        if mentioned else ""
    )
    data = {
        "model": DEEPSEEK_MODEL,
        "messages": [
            {
                "role": "system",
                "content": (
                    "Ти знаєш все про квіти. Відповіді чесні, без брехні. "
                    "Якщо щось невідомо - відповідай 'Вибачте, я не можу вам допомогти з цим питанням'.\n\n"
                    "Актуальний каталог магазину (назва | папка | кольори | ціна | наявність):\n"
                    f"{catalog}\n"
                    "Якщо клієнт питає про наявність, колір або папку — "
                    "відповідай ТІЛЬКИ за цим каталогом і називай конкретні товари."
                    f"{color_hint}"
                )
            },
            {"role": "user", "content": question}
        ],
        "temperature": 0.9,
        "max_tokens": 1000
    }
    try:
        r = requests.post(DEEPSEEK_URL, headers=headers, json=data, timeout=20)
        r.encoding = 'utf-8'
        r.raise_for_status()
        resp = r.json()
        choice = resp["choices"][0]
        content = choice["message"]["content"]
        if choice.get("finish_reason") == "length":
            content += "\n\n_(відповідь обірвано через обмеження довжини)_"
        return content
    except Exception as e:
        return f"Помилка: {str(e)}"


@router.callback_query(F.data == "ask_ai")
async def ask_ai_start(callback: types.CallbackQuery):
    ai_chat_active[callback.from_user.id] = True
    await callback.message.answer("Задавайте питання по квітам, ШІ дасть відповіді:")
    await callback.answer()


@router.message(F.text, AiChatActiveFilter())
async def ai_chat_handler(message: types.Message):
    question = message.text.strip()
    if not question:
        await message.reply("Порожньо, потрібен текст 😏")
        return

    await message.reply("Зачекайте... 🧠")
    answer = ask_deepseek(question)
    await message.reply(answer or "Упс, щось пішло не так... Ще раз?")

    ai_chat_active[message.from_user.id] = False
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Ще питання?", callback_data="ask_ai")],
        [InlineKeyboardButton(text="До меню", callback_data="back")],
        [InlineKeyboardButton(text="Запитати у адміна", callback_data="ask_mi")],
        [InlineKeyboardButton(text="Назад до каналу", url="https://t.me/kvitucha_mriya_info")]
    ])
    await message.answer("Далі?", reply_markup=markup)
