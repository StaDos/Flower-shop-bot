# ============ СТВОРЕННЯ ЗАМОВЛЕННЯ ЧЕРЕЗ ШІ ============

@dp.message(F.text == "🤖 Створити через ШІ")
async def ai_create_order_start(message: Message, state: FSMContext):
    if message.from_user.id not in ADMIN_IDS:
        await message.answer("⛔ Доступ заборонено")
        return
    await state.set_state(OrderStates.waiting_screenshot)
    await message.answer(
        "📸 Надішліть скріншот із даними покупця (ПІБ, адреса, телефон).\n\n"
        "Підтримуються фото з месенджерів (Viber, Telegram, WhatsApp тощо)."
    )


@dp.message(OrderStates.waiting_screenshot, F.photo)
async def ai_process_screenshot(message: Message, state: FSMContext):
    await message.answer("⏳ Обробляю скріншот...")

    photo = message.photo[-1]
    file_obj = await bot.get_file(photo.file_id)
    img_bytes = await bot.download_file(file_obj.file_path)
    image_bytes = img_bytes.read()

    ocr_text = await ocr_from_image(image_bytes)

    if not ocr_text or ocr_text.startswith("(помилка") or ocr_text.startswith("(OCR"):
        await message.answer(
            f"⚠️ Не вдалося розпізнати текст зі скріншоту.\n"
            f"Результат OCR: {ocr_text}\n\n"
            f"Спробуйте ще раз або скористайтеся звичайним введенням (📝 Створити замовлення)."
        )
        await state.clear()
        return

    await state.update_data(ocr_text=ocr_text)
    await state.set_state(OrderStates.waiting_product_comment)
    await message.answer(
        f"✅ Скріншот оброблено!\n\n"
        f"Тепер введіть список товарів у вільному форматі.\n"
        f"Наприклад:\n"
        f"Троянда червона 5 шт по 150\n"
        f"Лілія біла 3 шт по 200"
    )


@dp.message(OrderStates.waiting_screenshot)
async def ai_waiting_screenshot_invalid(message: Message):
    await message.answer("⚠️ Будь ласка, надішліть саме фото (скріншот), а не текст.")


@dp.message(OrderStates.waiting_product_comment)
async def ai_process_comment(message: Message, state: FSMContext):
    user_comment = message.text.strip()
    data = await state.get_data()
    ocr_text = data.get('ocr_text', '')

    await message.answer("🤖 Аналізую дані через DeepSeek...")

    result = await parse_with_deepseek(ocr_text, user_comment)

    if result is None:
        await message.answer(
            "❌ Не вдалося розпізнати дані. Спробуйте ще раз або скористайтеся звичайним введенням."
        )
        await state.clear()
        return

    await state.update_data(ai_result=result)
    await state.set_state(OrderStates.waiting_ai_confirmation)

    confirmation_text = build_confirmation_text(result)
    await message.answer(
        f"📋 Перевірте дані:\n\n{confirmation_text}",
        reply_markup=build_confirmation_keyboard()
    )


# ---------- Обробка кнопок підтвердження ----------

@dp.callback_query(F.data == "ai_confirm_yes")
async def ai_confirm_yes(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    data = await state.get_data()
    result = data.get('ai_result')

    if not result:
        await callback.message.answer("❌ Помилка: дані втрачено. Почніть заново.")
        await state.clear()
        return

    items = result.get('items', [])
    if not items:
        await callback.message.answer("❌ Помилка: немає товарів")
        await state.clear()
        return

    total_amount = sum(item['price'] * item['quantity'] for item in items)
    now = datetime.now(ZoneInfo('Europe/Kiev')).strftime('%Y-%m-%d %H:%M:%S')
    group_id = f"GRP-AI-{datetime.now().strftime('%Y%m%d%H%M%S')}-{callback.from_user.id}"

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    for item in items:
        cursor.execute('''
            INSERT INTO orders (full_name, address, phone, product, quantity, price_per_unit, total_amount, created_date, order_group)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            result.get('full_name', ''),
            result.get('address', ''),
            result.get('phone', ''),
            item['product'],
            item['quantity'],
            item['price'],
            item['quantity'] * item['price'],
            now,
            group_id
        ))

    conn.commit()
    conn.close()

    await asyncio.to_thread(append_to_google_sheet,
        {
            'full_name': result.get('full_name', ''),
            'address': result.get('address', ''),
            'phone': result.get('phone', '')
        },
        [{'product': i['product'], 'quantity': i['quantity'], 'price': i['price'], 'total': i['quantity'] * i['price']} for i in items]
    )

    items_text = "\n".join([
        f"🌺 {item['product']}\n   📦 {item['quantity']} шт. × {item['price']:.2f} грн = {item['quantity'] * item['price']:.2f} грн"
        for item in items
    ])

    await callback.message.answer(
        f"✅ Замовлення збережено!\n\n"
        f"👤 ПІБ: {result.get('full_name', '—')}\n"
        f"📍 Адреса: {result.get('address', '—')}\n"
        f"📞 Телефон: {result.get('phone', '—')}\n\n"
        f"📋 Товари:\n{items_text}\n\n"
        f"💰 Загальна сума: {total_amount:.2f} грн\n"
        f"📅 Дата: {now}\n\n"
        f"Дякуємо! 🌸"
    )
    await state.clear()


@dp.callback_query(F.data == "ai_cancel")
async def ai_cancel(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.clear()
    await callback.message.answer("❌ Замовлення скасовано.")


@dp.callback_query(F.data == "ai_edit")
async def ai_edit(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    await state.set_state(OrderStates.waiting_edit_field)
    await callback.message.answer(
        "✏️ Яке поле потрібно виправити?",
        reply_markup=build_edit_fields_keyboard()
    )


# ---------- Редагування полів ----------

@dp.callback_query(F.data.startswith("edit_field_"))
async def edit_field_select(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    field = callback.data.replace("edit_field_", "")
    await state.update_data(editing_field=field)

    field_names = {
        'full_name': 'ПІБ',
        'address': 'адресу',
        'phone': 'номер телефону',
        'items': 'список товарів (формат: Назва 3 шт по 50)'
    }

    await state.set_state(OrderStates.waiting_edit_field)
    await callback.message.answer(
        f"Введіть нове значення для поля «{field_names.get(field, field)}»:"
    )


@dp.callback_query(F.data == "edit_back_to_card")
async def edit_back_to_card(callback: CallbackQuery, state: FSMContext):
    await callback.answer()
    data = await state.get_data()
    result = data.get('ai_result')
    if result:
        await state.set_state(OrderStates.waiting_ai_confirmation)
        confirmation_text = build_confirmation_text(result)
        await callback.message.answer(
            f"📋 Поточні дані:\n\n{confirmation_text}",
            reply_markup=build_confirmation_keyboard()
        )
    else:
        await callback.message.answer("❌ Дані втрачено. Почніть заново.")
        await state.clear()


@dp.message(OrderStates.waiting_edit_field)
async def edit_field_value(message: Message, state: FSMContext):
    data = await state.get_data()
    field = data.get('editing_field')
    result = data.get('ai_result', {})
    new_value = message.text.strip()

    if field == 'items':
        prompt = f"""Перетвори цей список товарів у JSON-масив:
[{{"product": "назва", "quantity": число, "price": число}}]
Поверни ТІЛЬКИ масив JSON, без зайвого тексту.

Товари:
{new_value}"""
        try:
            response = await asyncio.to_thread(
                lambda: DEEPSEEK_CLIENT.chat.completions.create(
                    model=DEEPSEEK_MODEL,
                    messages=[
                        {"role": "system", "content": "Ти — точний JSON-екстрактор. Відповідай ТІЛЬКИ масивом JSON."},
                        {"role": "user", "content": prompt}
                    ],
                    temperature=0.0,
                    max_tokens=500
                )
            )
            raw = response.choices[0].message.content.strip()
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[1]
                if raw.endswith("```"):
                    raw = raw.rsplit("```", 1)[0]
                raw = raw.strip()
            new_items = json.loads(raw)
            result['items'] = new_items
        except Exception as e:
            logging.error(f"Edit items parse error: {e}")
            await message.answer(f"❌ Не вдалося розпізнати товари. Спробуйте формат: Назва 3 шт по 50")
            return
    else:
        result[field] = new_value

    await state.update_data(ai_result=result)
    await state.set_state(OrderStates.waiting_ai_confirmation)

    confirmation_text = build_confirmation_text(result)
    await message.answer(
        f"✅ Поле оновлено!\n\n{confirmation_text}",
        reply_markup=build_confirmation_keyboard()
    )