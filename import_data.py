import sqlite3

# Твої дані з таблиці
data = [
    (9, "Гіацинти", "Корінці", 5, "Ранні весняні квіточки з особливим ароматом", "AgACAgIAAxkBAAICjmmq5D9UgNle8XwQCDT9ezW1qnIzAAJJFmsbxMtZSdSiub2hdWyHAQADAgADeAADOgQ", 0),
    (12, "Хрізантема мультифлора рожева", "Корінці", 15, "Кущова хрізантема, яскраво- рожевого кольору.", "AgACAgIAAxkBAAICs2mq6FUZvsNQjYWnqMEM9GBg1qNQAAJ0FmsbxMtZSepmvexPKJ_kAQADAgADeQADOgQ", 0),
    (14, "Хрізантема мультифлора біла", "Корінці", 15, "Кущова хрізантема білого кольору", "AgACAgIAAxkBAAICy2mq6QkqWd_pW7H86xn4u1B_PsJxAAKBFmsbxMtZSdOgNMjKoBPJAQADAgADeQADOgQ", 0),
    (32, "Ромашка Геліопсис", "Корінці", 15, "Високі  многорічні кущі до 80 см, багато суцвіть, та довготривале цвітіння.", "AgACAgIAAxkBAAID02mulCbuV2ksLjmP3CB6FZ9pgZmdAAK5FGsbqWF5SUaE5RIi0FQuAQADAgADeAADOgQ", 0),
    (34, "Айстра Альпійська, многорічна", "Корінці", 50, "Невеличкі кущі з рясним цвітінням , чудово прикрасить ваш двір", "AgACAgIAAxkBAAID62mulSaJj_dvQoTq7GJLvLo-xRDeAALDFGsbqWF5SbA7foJCHULqAQADAgADbQADOgQ", 38),
    (36, "Цибуля декоративна", "Корінці", 5, "Декоративна невисока рослина", "AgACAgIAAxkBAAIEZGnqZA1TO_Q7kXkEeX7XvHM2r-45AALGFmsbeeZYS_wCZlri_fFeAQADAgADbQADOwQ", 0),
    (37, "Часник декоративний", "Корінці", 20, "Багаторічна рослина з запахом часника", "AgACAgIAAxkBAAIEeWnqZW0XSzNAQ2xnEETo3NxFJHhpAALTFmsbeeZYSzzKIycuxuKbAQADAgADeAADOwQ", 0),
    (43, "Айстра багаторічна", "Корінці", 20, "Многорічна рослина, швидко розмножується через коріння", "AgACAgIAAxkBAAIExmnqaf0BHU9loabxBTlLLEMjXrXVAAMXaxt55lhLJgsJ1xeOrR8BAAMCAAN4AAM7BA", 200),
    (44, "Хрізантема мультіфлора рожева 2", "Корінці", 15, "Кущова хрізантема рожевого кольору", "AgACAgIAAxkBAAIFHmnt6t1DrTdmz7DzgGD7TN162aRsAAKHFmsbpKtxSwnHnE8CEjO2AQADAgADeQADOwQ", 0),
    (46, "Хрізантема мультіфлора рожева 1", "Корінці", 15, "Кущова хрізантема рожевого кольору", "AgACAgIAAxkBAAIFNmnt66zQwNDw1V68DfMkDDm2oeyNAAKGFmsbpKtxS07Ok59uMBQSAQADAgADeQADOwQ", 0),
    (47, "Хрізантема мультіфлора біла 2", "Корінці", 15, "Кущова хрізантема білого кольору", "AgACAgIAAxkBAAIFQmnt7AOPFCb_9MoKOvoe4-z5wQiqAAKFFmsbpKtxSz7EuL_W7WIjAQADAgADeQADOwQ", 0),
    (48, "Хрізантема мультіфлора червона", "Корінці", 15, "Кущова хрізантема червоного кольору", "AgACAgIAAxkBAAIFTmnt7FIm8Ik4EroiE7AssiEinlj4AAKJFmsbpKtxS9a57XDnIs9RAQADAgADeQADOwQ", 0),
    (49, "Хрізантема мультіфлора червона 2", "Корінці", 15, "Кущова хрізантема червоного кольору", "AgACAgIAAxkBAAIFWmnt7LI__JjDS4cRBlL5dPWNSdhbAAKKFmsbpKtxSybskGDAuAWlAQADAgADeQADOwQ", 0),
    (50, "Хрізантема мультіфлора (смугаста)", "Корінці", 15, "Кущова хрізантема з яскравим кольором", "AgACAgIAAxkBAAIFZmnt7RfIRyRF3VegH1MLAUrr65GLAAKLFmsbpKtxS5ddCgFfo8ZcAQADAgADeQADOwQ", 0),
    (51, "Гіпсофіла \"Сніжок\"", "Розсада", 50, "Багаторічна рослина до 90 см з дрібними махровими квітками. Цвіте на 2-3 рік після посіву", "AgACAgIAAyEFAATBGs6oAAMuafQ7LYH3aZdWi5NdJHIfOU4HPeEAAnATaxuggKFLWDKpnbX0NOIBAAMCAAN4AAM7BA", 40),
    (53, "Безсмертник Султан", "Розсада", 5, "Однорічна трав'яниста рослина, висотою 40-50 см. Квітки дрібні, зібрані в суцвіття", "AgACAgIAAxkBAAIHR2oHMvmilGKjdfYuXn0NazVkGg8GAAJdF2sbG805SBDJrNl8udESAQADAgADeQADOwQ", 0)
]

def migrate_data():
    conn = sqlite3.connect("shop.db")
    cursor = conn.cursor()
    
    for item in data:
        # Перевіряємо статус (якщо остача > 0, то в наявності = 1)
        in_stock = 1 if item[6] > 0 else 0
        
        # Для вітрини ми поки замінимо file_id Telegram на заглушку-картинку, 
        # бо Mini App в браузері не вміє показувати фото напряму з file_id Телеграму
        temp_image = "https://images.unsplash.com/photo-1596700683416-2580795cdd05?w=500"
        
        cursor.execute("""
            INSERT OR REPLACE INTO products (id, name, category, price, description, image_url, in_stock)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (item[0], item[1], item[2], item[3], item[4], temp_image, in_stock))
        
    conn.commit()
    conn.close()
    print(f"✅ {len(data)} товарів успішно завантажено в базу shop.db!")

if __name__ == "__main__":
    migrate_data()
