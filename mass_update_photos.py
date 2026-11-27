import asyncio
import sqlite3
import os
from aiogram import Bot
from config import MAIN_BOT_TOKEN  # Використовуємо токен основного бота

# Список ID товарів і їх file_id з import_data.py
photos_to_update = [
    (9, "AgACAgIAAxkBAAICjmmq5D9UgNle8XwQCDT9ezW1qnIzAAJJFmsbxMtZSdSiub2hdWyHAQADAgADeAADOgQ"),
    (12, "AgACAgIAAxkBAAICs2mq6FUZvsNQjYWnqMEM9GBg1qNQAAJ0FmsbxMtZSepmvexPKJ_kAQADAgADeQADOgQ"),
    (14, "AgACAgIAAxkBAAICy2mq6QkqWd_pW7H86xn4u1B_PsJxAAKBFmsbxMtZSdOgNMjKoBPJAQADAgADeQADOgQ"),
    (32, "AgACAgIAAxkBAAID02mulCbuV2ksLjmP3CB6FZ9pgZmdAAK5FGsbqWF5SUaE5RIi0FQuAQADAgADeAADOgQ"),
    (34, "AgACAgIAAxkBAAID62mulSaJj_dvQoTq7GJLvLo-xRDeAALDFGsbqWF5SbA7foJCHULqAQADAgADbQADOgQ"),
    (36, "AgACAgIAAxkBAAIEZGnqZA1TO_Q7kXkEeX7XvHM2r-45AALGFmsbeeZYS_wCZlri_fFeAQADAgADbQADOwQ"),
    (37, "AgACAgIAAxkBAAIEeWnqZW0XSzNAQ2xnEETo3NxFJHhpAALTFmsbeeZYSzzKIycuxuKbAQADAgADeAADOwQ"),
    (43, "AgACAgIAAxkBAAIExmnqaf0BHU9loabxBTlLLEMjXrXVAAMXaxt55lhLJgsJ1xeOrR8BAAMCAAN4AAM7BA"),
    (44, "AgACAgIAAxkBAAIFHmnt6t1DrTdmz7DzgGD7TN162aRsAAKHFmsbpKtxSwnHnE8CEjO2AQADAgADeQADOwQ"),
    (46, "AgACAgIAAxkBAAIFNmnt66zQwNDw1V68DfMkDDm2oeyNAAKGFmsbpKtxS07Ok59uMBQSAQADAgADeQADOwQ"),
    (47, "AgACAgIAAxkBAAIFQmnt7AOPFCb_9MoKOvoe4-z5wQiqAAKFFmsbpKtxSz7EuL_W7WIjAQADAgADeQADOwQ"),
    (48, "AgACAgIAAxkBAAIFTmnt7FIm8Ik4EroiE7AssiEinlj4AAKJFmsbpKtxS9a57XDnIs9RAQADAgADeQADOwQ"),
    (49, "AgACAgIAAxkBAAIFWmnt7LI__JjDS4cRBlL5dPWNSdhbAAKKFmsbpKtxSybskGDAuAWlAQADAgADeQADOwQ"),
    (50, "AgACAgIAAxkBAAIFZmnt7RfIRyRF3VegH1MLAUrr65GLAAKLFmsbpKtxS5ddCgFfo8ZcAQADAgADeQADOwQ"),
    (51, "AgACAgIAAyEFAATBGs6oAAMuafQ7LYH3aZdWi5NdJHIfOU4HPeEAAnATaxuggKFLWDKpnbX0NOIBAAMCAAN4AAM7BA"),
    (53, "AgACAgIAAxkBAAIHR2oHMvmilGKjdfYuXn0NazVkGg8GAAJdF2sbG805SBDJrNl8udESAQADAgADeQADOwQ")
]

async def main():
    bot = Bot(token=MAIN_BOT_TOKEN)
    conn = sqlite3.connect("shop.db")
    cursor = conn.cursor()

    # Переконуємося, що папка для фото існує
    os.makedirs("frontend/images", exist_ok=True)

    for product_id, file_id in photos_to_update:
        file_name = f"product_{product_id}.jpg"
        file_path = os.path.join("frontend", "images", file_name)
        web_url = f"/images/{file_name}"  # відносний шлях для FastAPI

        try:
            # Завантажуємо фото з Telegram-серверів
            await bot.download(file_id, destination=file_path)
            # Записуємо відносний шлях у БД
            cursor.execute("UPDATE products SET image_url = ? WHERE id = ?", (web_url, product_id))
            conn.commit()
            print(f"✅ Товар #{product_id} – фото збережено як {file_name}")
        except Exception as e:
            print(f"❌ Товар #{product_id} – помилка: {e}")

    conn.close()
    await bot.session.close()
    print("Готово! Усі фото завантажено.")

if __name__ == "__main__":
    asyncio.run(main())
