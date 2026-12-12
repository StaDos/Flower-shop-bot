import os
from datetime import datetime
from aiogram import Router, types, F, Bot
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton, FSInputFile
from config import ADMIN_IDS
from states.forms import AddProductState, BloomAddState, DeleteProductState, BloomDeleteState
from utils.db import (
    get_all_products, add_product as db_add_product,
    delete_product, update_product_photo, toggle_product,
    get_all_blooming, add_blooming, delete_blooming,
    get_categories, update_product_colors
)
from utils.colors import COLOR_OPTIONS, COLOR_EMOJI, join_colors, parse_colors, format_colors

router = Router()

def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS

# ============================
# /com
# ============================
@router.message(Command("com"))
async def cmd_com(message: types.Message):
    if not is_admin(message.from_user.id):
        return
    text = (
        "📋 <b>Адмін-команди:</b>\n\n"
        "/add — додати новий товар (папка + кольори)\n"
        "/delete — видалити товар\n"
        "/toggle ID — змінити наявність товару\n"
        "/colors ID — змінити кольори товару\n"
        "/clear_catalog — видалити всі товари (🚨)\n"
        "/bloom_add — додати запис «Що цвіте зараз»\n"
        "/bloom_del — видалити запис «Що цвіте зараз»\n"
        "/bloom_list — переглянути всі записи\n"
        "/com — це меню"
    )
    await message.answer(text, parse_mode="HTML")

# ============================
# /add
# ============================
def build_category_keyboard() -> InlineKeyboardMarkup:
    """Клавіатура вибору тематичної папки: існуючі категорії + «нова» + «без папки»."""
    rows = []
    for cat in get_categories():
        # callback_data обмежена 64 байтами — ріжемо довгі назви
        rows.append([InlineKeyboardButton(text=f"📁 {cat}", callback_data=f"addcat_{cat[:40]}")])
    rows.append([InlineKeyboardButton(text="➕ Нова папка", callback_data="addcat_new")])
    rows.append([InlineKeyboardButton(text="Без папки", callback_data="addcat_skip")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def build_colors_keyboard(selected: list[str]) -> InlineKeyboardMarkup:
    """Клавіатура мультивибору кольорів. Обрані позначені ✅."""
    rows, row = [], []
    for color in COLOR_OPTIONS:
        mark = "✅ " if color in selected else ""
        row.append(InlineKeyboardButton(
            text=f"{mark}{COLOR_EMOJI.get(color, '🎨')} {color}",
            callback_data=f"addcolor_{color}"
        ))
        if len(row) == 2:
            rows.append(row)
            row = []
    if row:
        rows.append(row)
    rows.append([InlineKeyboardButton(text="Готово ➡️", callback_data="addcolor_done")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


@router.message(Command("add"))
async def cmd_add(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await message.reply("Доступа нет, извини 😛")
        return
    await state.clear()
    await state.set_state(AddProductState.waiting_for_name)
    await message.reply("Окей, добавляем новый товар.\n\n1. Название 🌹")

@router.message(AddProductState.waiting_for_name)
async def add_name(message: types.Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await state.set_state(AddProductState.waiting_for_category)
    await message.reply(
        "2. Тематична папка (категорія).\nОбери існуючу або натисни «➕ Нова папка»:",
        reply_markup=build_category_keyboard()
    )

@router.callback_query(AddProductState.waiting_for_category, F.data.startswith("addcat_"))
async def add_category_choice(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    value = callback.data[len("addcat_"):]
    if value == "new":
        await callback.message.edit_text("Введи назву нової папки (наприклад: Айстра):")
        await callback.answer()
        return
    category = "" if value == "skip" else value
    await state.update_data(category=category)
    await state.set_state(AddProductState.waiting_for_price)
    await callback.message.edit_text(
        f"Папка: {category or 'без папки'}\n\n3. Цена (число)"
    )
    await callback.answer()

@router.message(AddProductState.waiting_for_category)
async def add_category_text(message: types.Message, state: FSMContext):
    """Адмін вводить назву нової папки текстом."""
    category = (message.text or "").strip()
    if not category:
        await message.reply("Введи назву папки текстом або натисни кнопку вище.")
        return
    await state.update_data(category=category)
    await state.set_state(AddProductState.waiting_for_price)
    await message.reply(f"Папка: {category}\n\n3. Цена (число)")

@router.message(AddProductState.waiting_for_price)
async def add_price(message: types.Message, state: FSMContext):
    try:
        price = float(message.text.replace(',', '.').strip())
    except ValueError:
        await message.reply("Только число, попробуй снова")
        return
    await state.update_data(price=price)
    await state.set_state(AddProductState.waiting_for_description)
    await message.reply("4. Описание (можно с эмодзи)")

@router.message(AddProductState.waiting_for_description)
async def add_desc(message: types.Message, state: FSMContext):
    await state.update_data(description=message.text.strip())
    await state.set_state(AddProductState.waiting_for_photo)
    await message.reply("5. Фото товара (отправь фото или напиши /skip)")

@router.message(AddProductState.waiting_for_photo)
async def add_photo(message: types.Message, state: FSMContext, bot: Bot):
    if message.photo:
        file_id = message.photo[-1].file_id
        await state.update_data(photo=file_id, photo_used=True)
        await state.set_state(AddProductState.waiting_for_stock)
        await message.reply("Фото принято. 6. Остаток на складе (число)")
    elif message.text and message.text.strip().lower() in ['/skip', 'без', 'нет']:
        await state.update_data(photo='', photo_used=False)
        await state.set_state(AddProductState.waiting_for_stock)
        await message.reply("Без фото ок. 6. Остаток на складе (число)")
    else:
        await message.reply("Отправь фото или /skip")

@router.message(AddProductState.waiting_for_stock)
async def add_stock(message: types.Message, state: FSMContext):
    try:
        stock = int(message.text.strip())
    except ValueError:
        await message.reply("Только целое число")
        return
    await state.update_data(stock=stock, colors=[])
    await state.set_state(AddProductState.waiting_for_colors)
    await message.reply(
        "7. Кольори товару — натискай потрібні (можна кілька), потім «Готово ➡️».\n"
        "Якщо кольорів немає — одразу «Готово».",
        reply_markup=build_colors_keyboard([])
    )

@router.callback_query(AddProductState.waiting_for_colors, F.data.startswith("addcolor_"))
async def add_color_toggle(callback: types.CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    value = callback.data[len("addcolor_"):]
    data = await state.get_data()
    selected = data.get("colors", [])

    if value == "done":
        await state.update_data(colors=selected)
        if data.get("edit_colors_id"):
            # Режим /colors ID — зберігаємо одразу, без підтвердження
            product_id = data["edit_colors_id"]
            await state.clear()
            update_product_colors(product_id, join_colors(selected))
            await callback.message.edit_text(
                f"✅ Кольори товару #{product_id} оновлено: "
                f"{format_colors(join_colors(selected)) or 'не вказано'}"
            )
        else:
            await show_add_confirmation(callback.message, state)
        await callback.answer()
        return

    # Перемикаємо колір: обраний -> прибрати, інакше -> додати
    if value in selected:
        selected.remove(value)
    else:
        selected.append(value)
    await state.update_data(colors=selected)
    try:
        await callback.message.edit_reply_markup(reply_markup=build_colors_keyboard(selected))
    except Exception:
        pass  # повідомлення могло не змінитися — не критично
    await callback.answer(f"{'Прибрано' if value not in selected else 'Додано'}: {value}")


async def show_add_confirmation(message: types.Message, state: FSMContext):
    """Показує підсумок перед збереженням товару."""
    data = await state.get_data()
    colors = data.get("colors", [])
    text = (
        f"Проверь перед добавлением:\n\n"
        f"Название: {data.get('name')}\n"
        f"Папка: {data.get('category') or 'без папки'}\n"
        f"Цена: {data.get('price')} грн\n"
        f"Описание: {data.get('description')}\n"
        f"Фото: {'есть' if data.get('photo') else 'нет'}\n"
        f"Остаток: {data.get('stock')} шт.\n"
        f"Кольори: {format_colors(','.join(colors)) or 'не вказано'}"
    )
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Добавить ✅", callback_data="add_confirm"),
            InlineKeyboardButton(text="Отмена ❌", callback_data="add_cancel")
        ]
    ])
    await message.answer(text, reply_markup=markup)

@router.callback_query(F.data == "add_confirm")
async def add_confirm(callback: types.CallbackQuery, state: FSMContext, bot: Bot):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    data = await state.get_data()
    await state.clear()
    try:
        colors_str = join_colors(data.get('colors', []))
        product_id = db_add_product(
            data['name'], data.get('category', ''), data['price'],
            data['description'], '', data['stock'], colors_str
        )
        photo_msg = ""
        if data.get('photo_used') and data.get('photo'):
            try:
                file_info = await bot.get_file(data['photo'])
                downloaded = await bot.download_file(file_info.file_path)
                file_name = f"product_{product_id}.jpg"
                # Определяем корень проекта (на уровень выше, чем папка, где запущен бот)
                # __file__ - это путь к текущему файлу.
                base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
                # Заходим в корневую папку frontend/images
                images_dir = os.path.join(base_dir, 'frontend', 'images')
                file_path = os.path.join(images_dir, file_name)
                os.makedirs(images_dir, exist_ok=True)
                with open(file_path, 'wb') as f:
                    f.write(downloaded.read())
                update_product_photo(product_id, f"/images/{file_name}")
                photo_msg = "\nФото збережено"
            except Exception as pe:
                photo_msg = f"\nПомилка фото: {pe}"
        await callback.message.edit_text(
            f"Товар добавлен!\nID: {product_id}\nНазвание: {data['name']}\n"
            f"Папка: {data.get('category') or 'без папки'}\n"
            f"Кольори: {format_colors(colors_str) or 'не вказано'}{photo_msg}"
        )
    except Exception as e:
        await callback.message.edit_text(f"Ошибка: {str(e)}")
    await callback.answer()

@router.callback_query(F.data == "add_cancel")
async def add_cancel(callback: types.CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text("Добавление отменено.")
    await callback.answer()

# ============================
# /delete
# ============================
@router.message(Command("delete"))
@router.message(Command("del"))
async def cmd_delete(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await message.reply("Не положено 😤")
        return
    products = get_all_products()
    if not products:
        await message.reply("Каталог порожній.")
        return
    text = "Список товарів (ID | Назва | Папка | Ціна | Залишок):\n\n"
    for prod in products:
        text += (
            f"{prod['id']} | {prod['name'][:40]} | {prod.get('category') or '—'} | "
            f"{prod['price']} грн | {prod['stock']} шт.\n"
        )
    text += "\nВведи ID товара, который хочешь удалить:"
    await state.set_state(DeleteProductState.waiting_for_id)
    await message.reply(text)

@router.message(DeleteProductState.waiting_for_id)
async def delete_get_id(message: types.Message, state: FSMContext):
    id_to_del = message.text.strip()
    if id_to_del.lower() in ['отмена', 'cancel', '/cancel']:
        await state.clear()
        await message.reply("Удаление отменено.")
        return
    products = get_all_products()
    prod_to_del = next((p for p in products if str(p['id']) == id_to_del), None)
    if not prod_to_del:
        await message.reply(f"Товар з ID {id_to_del} не знайдено.")
        return
    await state.update_data(del_id=id_to_del)
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Да, удалить ❌", callback_data=f"del_confirm_{id_to_del}"),
            InlineKeyboardButton(text="Нет, оставить", callback_data="del_cancel")
        ]
    ])
    await message.reply(
        f"Удалить товар?\nID: {id_to_del}\nНазвание: {prod_to_del['name']}",
        reply_markup=markup
    )

@router.callback_query(F.data.startswith("del_confirm_"))
async def del_confirm(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    prod_id = callback.data.split('_')[2]
    try:
        delete_product(prod_id)
        await callback.message.edit_text(f"Товар з ID {prod_id} видалено успішно.")
    except Exception as e:
        await callback.message.edit_text(f"Не удалось удалить: {str(e)}")
    await callback.answer()

@router.callback_query(F.data == "del_cancel")
async def del_cancel(callback: types.CallbackQuery):
    await callback.message.edit_text("Удаление отменено.")
    await callback.answer()

# ============================
# /toggle
# ============================
@router.message(Command("toggle"))
async def cmd_toggle(message: types.Message):
    if not is_admin(message.from_user.id):
        return
    try:
        product_id = int(message.text.split()[1])
    except (IndexError, ValueError):
        await message.reply("Використання: /toggle ID")
        return
    toggle_product(product_id)
    await message.reply(f"✅ Статус товару #{product_id} змінено.")

# ============================
# /colors ID — редагування кольорів існуючого товару
# ============================
@router.message(Command("colors"))
async def cmd_colors(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    parts = message.text.split()
    if len(parts) < 2 or not parts[1].isdigit():
        await message.reply("Використання: /colors ID")
        return
    product_id = int(parts[1])
    product = next((p for p in get_all_products() if p['id'] == product_id), None)
    if not product:
        await message.reply(f"Товар з ID {product_id} не знайдено.")
        return
    current = parse_colors(product.get('colors'))
    await state.clear()
    await state.update_data(edit_colors_id=product_id, colors=current)
    await state.set_state(AddProductState.waiting_for_colors)
    await message.reply(
        f"🎨 Кольори для «{product['name']}»\n"
        f"Зараз: {format_colors(product.get('colors')) or 'не вказано'}\n\n"
        "Натискай потрібні кольори, потім «Готово ➡️».",
        reply_markup=build_colors_keyboard(current)
    )


# ============================
# /bloom_add
# ============================
@router.message(Command("bloom_add"))
async def cmd_bloom_add(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await message.reply("Доступа немає 😛")
        return
    await state.clear()
    await state.set_state(BloomAddState.waiting_for_name)
    await message.reply("🌸 Додаємо запис у «Що цвіте зараз»\n\n1. Назва квітки/рослини:")

@router.message(BloomAddState.waiting_for_name)
async def bloom_add_name(message: types.Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await state.set_state(BloomAddState.waiting_for_description)
    await message.reply("2. Опис (необов'язково, можна /skip):")

@router.message(BloomAddState.waiting_for_description)
async def bloom_add_desc(message: types.Message, state: FSMContext):
    if message.text and message.text.strip().lower() in ['/skip', 'без', 'нет']:
        await state.update_data(description='')
    else:
        await state.update_data(description=message.text.strip())
    await state.set_state(BloomAddState.waiting_for_photo)
    await message.reply("3. Фото (надішли фото або напиши /skip):")

@router.message(BloomAddState.waiting_for_photo)
async def bloom_add_photo(message: types.Message, state: FSMContext, bot: Bot):
    data = await state.get_data()
    if message.photo:
        file_id = message.photo[-1].file_id
        try:
            file_info = await bot.get_file(file_id)
            downloaded = await bot.download_file(file_info.file_path)
            ext = os.path.splitext(file_info.file_path)[1] if file_info.file_path else '.jpg'
            filename = f"blooming_{int(datetime.now().timestamp())}{ext}"
            filepath = os.path.join('frontend', 'images', 'blooming', filename)
            os.makedirs('frontend/images/blooming', exist_ok=True)
            with open(filepath, 'wb') as f:
                f.write(downloaded.read())
            image_url = f"/images/blooming/{filename}"
            await message.reply("Фото збережено ✅")
        except Exception as e:
            await message.reply(f"Помилка збереження фото: {e}")
            image_url = ''
    elif message.text and message.text.strip().lower() in ['/skip', 'без', 'нет']:
        image_url = ''
    else:
        await message.reply("Надішли фото або /skip")
        return
    try:
        add_blooming(data['name'], data.get('description', ''), image_url)
        text = f"✅ Запис додано!\nНазва: {data['name']}\nОпис: {data.get('description', 'нема')}\nФото: {'є' if image_url else 'нема'}"
        await message.reply(text)
    except Exception as e:
        await message.reply(f"Помилка БД: {e}")
    await state.clear()

# ============================
# /bloom_del
# ============================
@router.message(Command("bloom_del"))
async def cmd_bloom_del(message: types.Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        await message.reply("Доступа немає 😛")
        return
    items = get_all_blooming()
    if not items:
        await message.reply("Список «Що цвіте зараз» порожній.")
        return
    text = "ID | Назва\n" + "\n".join([f"{i['id']} | {i['name'][:50]}" for i in items])
    text += "\n\nВведи ID запису для видалення:"
    await state.set_state(BloomDeleteState.waiting_for_id)
    await message.reply(text)

@router.message(BloomDeleteState.waiting_for_id)
async def bloom_del_get_id(message: types.Message, state: FSMContext):
    try:
        item_id = int(message.text.strip())
    except ValueError:
        await message.reply("Потрібне число — ID запису.")
        return
    items = get_all_blooming()
    item = next((i for i in items if i['id'] == item_id), None)
    if not item:
        await message.reply(f"Запис із ID {item_id} не знайдено.")
        return
    await state.update_data(bloom_del_id=item_id)
    markup = InlineKeyboardMarkup(inline_keyboard=[
        [
            InlineKeyboardButton(text="Так, видалити ❌", callback_data=f"bloom_del_ok_{item_id}"),
            InlineKeyboardButton(text="Скасувати", callback_data="bloom_del_no")
        ]
    ])
    await message.reply(f"Видалити «{item['name']}»?", reply_markup=markup)

@router.callback_query(F.data.startswith("bloom_del_ok_"))
async def bloom_del_ok(callback: types.CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    item_id = int(callback.data.split('_')[-1])
    delete_blooming(item_id)
    await callback.message.edit_text(f"Запис #{item_id} видалено ✅")
    await callback.answer()

@router.callback_query(F.data == "bloom_del_no")
async def bloom_del_no(callback: types.CallbackQuery):
    await callback.message.edit_text("Видалення скасовано ✅")
    await callback.answer()

# ============================
# /bloom_list
# ============================
@router.message(Command("bloom_list"))
async def cmd_bloom_list(message: types.Message, bot: Bot):
    if not is_admin(message.from_user.id):
        return
    items = get_all_blooming()
    if not items:
        await message.reply("Список «Що цвіте зараз» порожній 🌱")
        return
    for it in items:
        text = f"🌸 <b>{it['name']}</b> (ID: {it['id']})"
        if it.get('description'):
            text += f"\n{it['description']}"
        if it.get('image_url'):
            img_path = os.path.join('frontend', it['image_url'].lstrip('/'))
            if os.path.isfile(img_path):
                try:
                    await message.answer_photo(FSInputFile(img_path), caption=text, parse_mode="HTML")
                    continue
                except Exception:
                    pass
        await message.answer(text, parse_mode="HTML")
