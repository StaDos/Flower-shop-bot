from aiogram import Router, types, F, Bot
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from states.forms import FeedbackState
from utils.db import add_review, get_approved_reviews, moderate_review
from config import ADMIN_IDS
from keyboards.inline import feedback_intro

router = Router()

@router.callback_query(F.data == "feedback_intro")
async def feedback_intro_handler(callback: types.CallbackQuery):
    text = (
        "✨ Допоможіть нам "
        "стати краще! 🌟\n\n"
        "Залиште свій відгук "
        "або пропозицію щодо "
        "нашого магазину і "
        "гарантовано отримайте "
        "промокод на **знижку 10%** "
        "на наступну покупку! 🎁"
    )
    markup = feedback_intro()
    await callback.message.edit_text(text, reply_markup=markup, parse_mode="Markdown")
    await callback.answer()

@router.callback_query(F.data == "write_feedback")
async def write_feedback_handler(callback: types.CallbackQuery, state: FSMContext):
    await state.set_state(FeedbackState.waiting_for_text)
    await callback.message.answer(
        "Будь ласка, напишіть "
        "ваш відгук або пропозицію "
        "одним повідомленням "
        "нижче ⬇️"
    )
    await callback.answer()

@router.message(FeedbackState.waiting_for_text)
async def process_feedback(message: types.Message, state: FSMContext, bot: Bot):
    if message.text and message.text.startswith('/'):
        await state.clear()
        await message.answer("Операцію скасовано.")
        return

    feedback_text = message.text
    author_name = message.from_user.first_name or "Клієнт"

    review_id = add_review(author_name, feedback_text)

    admin_text = (
        f"📝 **НОВИЙ ВІДГУК "
        f"НА МОДЕРАЦІЮ**\n"
        f"Від: {author_name}\n\n"
        f"Текст: {feedback_text}"
    )
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="✅ Опублікувати",
                                 callback_data=f"appr_{review_id}"),
            InlineKeyboardButton(text="❌ Відхилити",
                                 callback_data=f"rej_{review_id}")
        ]
    ])
    for admin_id in ADMIN_IDS:
        try:
            await bot.send_message(admin_id, admin_text, reply_markup=markup, parse_mode="Markdown")
        except Exception as e:
            print(f"Помилка відправки "
                  f"адміну {admin_id}: {e}")

    promo_code = "KVITKA10"
    reply_text = (
        f"Щиро дякуємо за ваш "
        f"відгук! 🙏 Ми це дуже "
        f"цінуємо.\n\n"
        f"Ваш промокод на знижку "
        f"10%: `{promo_code}`\n\n"
        "Збережіть його і покажіть "
        "менеджеру при оформленні "
        "наступного замовлення!"
    )
    user_markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="До меню 🔙", callback_data="back")]
    ])
    await message.answer(reply_text, parse_mode='Markdown', reply_markup=user_markup)
    await state.clear()

@router.callback_query(F.data == "read_reviews")
async def read_reviews_handler(callback: types.CallbackQuery):
    approved = get_approved_reviews(limit=5)
    if not approved:
        await callback.answer(
            "Поки що немає "
            "опублікованих "
            "відгуків 😔",
            show_alert=True
        )
        return

    await callback.answer()
    text = "💬 **Останні відгуки "            "наших клієнтів:**\n\n"
    sep = "〰️〰️〰️〰️〰️〰️〰️"
    for username, review_text in approved:
        text += f"👤 **{username}**:\n_{review_text}_\n{sep}\n"

    markup = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="Залишити свій "
                                   "відгук 📝",
                             callback_data="feedback_intro")],
        [InlineKeyboardButton(text="До меню 🔙", callback_data="back")]
    ])
    await callback.message.edit_text(text, reply_markup=markup, parse_mode="Markdown")

@router.callback_query(F.data.startswith("appr_"))
async def approve_review(callback: types.CallbackQuery):
    review_id = callback.data.split("_")[1]
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer()
        return
    moderate_review('appr', review_id)
    new_text = callback.message.text or ""
    await callback.message.edit_text(
        f"{new_text}\n\n✅ *ОПУБЛІКОВАНО*",
        parse_mode="Markdown"
    )
    await callback.answer()

@router.callback_query(F.data.startswith("rej_"))
async def reject_review(callback: types.CallbackQuery):
    review_id = callback.data.split("_")[1]
    if callback.from_user.id not in ADMIN_IDS:
        await callback.answer()
        return
    moderate_review('rej', review_id)
    new_text = callback.message.text or ""
    await callback.message.edit_text(
        f"{new_text}\n\n❌ *ВІДХИЛЕНО*",
        parse_mode="Markdown"
    )
    await callback.answer()
