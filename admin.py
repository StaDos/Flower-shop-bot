import os
import sqlite3
from aiogram import Router, F, Bot
from aiogram.types import Message
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

router = Router()

# Стан для очікування фото
class UpdatePhotoState(StatesGroup):
    waiting_for_photo = State()

# Стан для очікування другого фото
class UpdatePhoto2State(StatesGroup):
    waiting_for_photo2 = State()

# Команда /photo [ID_товару]
@router.message(Command("photo"))
async def cmd_update_photo(message: Message, state: FSMContext):
    # Перевірка на адміна (додай свій ADMIN_ID)
    ADMIN_IDS = [7504177685] 
    if message.from_user.id not in ADMIN_IDS:
        return

    # Витягуємо ID товару з команди (наприклад: /photo 12)
    parts = message.text.split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Введи команду так: `/photo ID_товару` (наприклад: `/photo 12`)", parse_mode="Markdown")
        return
        
    product_id = int(parts[1])
    
    # Перевіряємо, чи є такий товар
    conn = sqlite3.connect("data/shop.db")
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM products WHERE id = ?", (product_id,))
    product = cursor.fetchone()
    conn.close()
    
    if not product:
        await message.answer(f"❌ Товар з ID {product_id} не знайдено.")
        return

    # Зберігаємо ID в пам'ять
    await state.update_data(product_id=product_id)
    await state.set_state(UpdatePhotoState.waiting_for_photo)
    
    await message.answer(f"📸 Оновлюємо фото для: **{product[0]}**\n\nНадішли мені нове фото прямо сюди:", parse_mode="Markdown")

# Обробка отриманого фото
@router.message(StateFilter(UpdatePhotoState.waiting_for_photo), F.photo)
async def process_new_photo(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    product_id = data["product_id"]
    
    # Беремо найкращу якість фото (останнє в масиві)
    photo = message.photo[-1]
    file_id = photo.file_id
    
    # Створюємо шлях, куди збережемо файл на сервері
    file_name = f"product_{product_id}.jpg"
    file_path = os.path.join("frontend", "images", file_name)
    
    # Завантажуємо фотографію з Telegram прямо на твій сервер!
    await bot.download(photo, destination=file_path)
    
    # Шлях, який буде розуміти вітрина (Mini App)
    web_url = f"/images/{file_name}"
    
    # Оновлюємо базу даних
    conn = sqlite3.connect("data/shop.db")
    cursor = conn.cursor()
    cursor.execute("UPDATE products SET image_url = ? WHERE id = ?", (web_url, product_id))
    conn.commit()
    conn.close()
    
    await state.clear()
    await message.answer(f"✅ Фото для товару #{product_id} успішно оновлено!\nВоно вже з'явилося на вітрині.")


@router.message(Command("addphoto2"))
async def cmd_addphoto2(message: Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        return

    parts = message.text.split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Використання: /addphoto2 ID_товару")
        return

    product_id = int(parts[1])

    conn = sqlite3.connect("data/shop.db")
    cursor = conn.cursor()
    cursor.execute("SELECT name FROM products WHERE id = ?", (product_id,))
    product = cursor.fetchone()
    conn.close()

    if not product:
        await message.answer(f"❌ Товар з ID {product_id} не знайдено.")
        return

    await state.update_data(product_id=product_id)
    await state.set_state(UpdatePhoto2State.waiting_for_photo2)
    await message.answer(f"📸 Надішли друге фото (цвітіння) для: **{product[0]}**", parse_mode="Markdown")

@router.message(StateFilter(UpdatePhoto2State.waiting_for_photo2), F.photo)
async def process_second_photo(message: Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    product_id = data["product_id"]

    photo = message.photo[-1]
    file_id = photo.file_id

    file_name = f"product_{product_id}_bloom.jpg"
    file_path = os.path.join("frontend", "images", file_name)

    await bot.download(photo, destination=file_path)

    web_url = f"/images/{file_name}"

    conn = sqlite3.connect("data/shop.db")
    cursor = conn.cursor()
    cursor.execute("UPDATE products SET image_url2 = ? WHERE id = ?", (web_url, product_id))
    conn.commit()
    conn.close()

    await state.clear()
    await message.answer(f"✅ Друге фото для товару #{product_id} оновлено!")
