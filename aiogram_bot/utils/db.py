import sqlite3
import os

DB_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '..', 'data')

# Колонки, які могли з'явитися вже після першого створення таблиці products.
# Формат: (назва колонки, SQL-тип із DEFAULT).
# Міграція нижче додає їх, якщо в старій базі їх ще немає.
PRODUCT_MIGRATIONS = [
    ("colors", "TEXT DEFAULT ''"),
    # status керує доступністю товару на вітрині (db_shop.get_all_products).
    # DEFAULT 'in_stock' — щоб товари, додані з бота, одразу були доступні.
    ("status", "TEXT DEFAULT 'in_stock'"),
]


def _migrate_products(cursor):
    """Додає відсутні колонки в таблицю products (ідемпотентно).

    SQLite не має `ADD COLUMN IF NOT EXISTS`, тому спершу читаємо
    список наявних колонок через PRAGMA table_info.
    """
    cursor.execute("PRAGMA table_info(products)")
    existing = {row[1] for row in cursor.fetchall()}
    for column, definition in PRODUCT_MIGRATIONS:
        if column not in existing:
            cursor.execute(f"ALTER TABLE products ADD COLUMN {column} {definition}")


def init_db():
    """Створює таблиці, якщо їх немає"""
    conn = sqlite3.connect(os.path.join(DB_DIR, "shop.db"))
    c = conn.cursor()
    # Таблиця замовлень
    c.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            username TEXT,
            items TEXT NOT NULL,
            total REAL NOT NULL,
            status TEXT DEFAULT 'Нове',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    # Таблиця товарів (спільна з веб-додатком)
    c.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT DEFAULT '',
            price REAL NOT NULL DEFAULT 0,
            description TEXT DEFAULT '',
            image_url TEXT DEFAULT '',
            stock INTEGER DEFAULT 0,
            in_stock INTEGER DEFAULT 0,
            colors TEXT DEFAULT '',
            status TEXT DEFAULT 'in_stock'
        )
    """)
    # Для старих баз додаємо нові колонки (colors тощо)
    _migrate_products(c)
    # Таблиця «Що цвіте зараз»
    c.execute("""
        CREATE TABLE IF NOT EXISTS blooming (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            description TEXT DEFAULT '',
            image_url TEXT DEFAULT '',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    conn.commit()
    conn.close()

    # Окрема база для відгуків
    conn_rev = sqlite3.connect(os.path.join(DB_DIR, "reviews.db"))
    cr = conn_rev.cursor()
    cr.execute("""
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL,
            text TEXT NOT NULL,
            status TEXT DEFAULT 'pending'
        )
    """)
    conn_rev.commit()
    conn_rev.close()

def add_order(user_id, username, items_text, total):
    """Зберегти замовлення в БД"""
    conn = sqlite3.connect(os.path.join(DB_DIR, "shop.db"))
    c = conn.cursor()
    c.execute(
        "INSERT INTO orders (user_id, username, items, total) VALUES (?, ?, ?, ?)",
        (user_id, username, items_text, total)
    )
    conn.commit()
    conn.close()

def get_user_orders(user_id, limit=5):
    """Отримати останні замовлення користувача"""
    conn = sqlite3.connect(os.path.join(DB_DIR, "shop.db"))
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute(
        "SELECT * FROM orders WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
        (user_id, limit)
    )
    orders = [dict(row) for row in c.fetchall()]
    conn.close()
    return orders

def get_all_products(only_in_stock=False):
    conn = sqlite3.connect(os.path.join(DB_DIR, "shop.db"))
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    if only_in_stock:
        c.execute("SELECT * FROM products WHERE in_stock > 0")
    else:
        c.execute("SELECT * FROM products")
    products = [dict(row) for row in c.fetchall()]
    conn.close()
    return products

def add_product(name, category, price, description, image_url, stock, colors=""):
    """Додає товар. `colors` — рядок через кому ("рожевий,білий").

    Колонку `status` заповнюємо явно: саме вона керує доступністю товару
    на вітрині (db_shop.get_all_products фільтрує за status). Без цього
    товар отримував status = NULL, і сайт вважав його недоступним.
    """
    conn = sqlite3.connect(os.path.join(DB_DIR, "shop.db"))
    c = conn.cursor()
    status = "in_stock" if stock and stock > 0 else "out_of_stock"
    c.execute(
        "INSERT INTO products (name, category, price, description, image_url, stock, in_stock, colors, status) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
        (name, category, price, description, image_url, stock, stock, colors, status)
    )
    conn.commit()
    product_id = c.lastrowid
    conn.close()
    return product_id


def update_product_colors(product_id, colors):
    """Оновлює кольори товару (рядок через кому)."""
    conn = sqlite3.connect(os.path.join(DB_DIR, "shop.db"))
    c = conn.cursor()
    c.execute("UPDATE products SET colors = ? WHERE id = ?", (colors, product_id))
    conn.commit()
    conn.close()


def get_categories():
    """Повертає список унікальних непорожніх категорій (для кнопок вибору)."""
    conn = sqlite3.connect(os.path.join(DB_DIR, "shop.db"))
    c = conn.cursor()
    c.execute(
        "SELECT DISTINCT category FROM products "
        "WHERE category IS NOT NULL AND TRIM(category) != '' ORDER BY category"
    )
    categories = [row[0] for row in c.fetchall()]
    conn.close()
    return categories


def get_products_by_color(color):
    """Товари, у яких у полі colors згадується вказаний колір."""
    conn = sqlite3.connect(os.path.join(DB_DIR, "shop.db"))
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM products WHERE colors LIKE ?", (f"%{color}%",))
    products = [dict(row) for row in c.fetchall()]
    conn.close()
    return products

def delete_product(product_id):
    conn = sqlite3.connect(os.path.join(DB_DIR, "shop.db"))
    c = conn.cursor()
    c.execute("DELETE FROM products WHERE id = ?", (product_id,))
    conn.commit()
    conn.close()

def update_product_photo(product_id, image_url):
    conn = sqlite3.connect(os.path.join(DB_DIR, "shop.db"))
    c = conn.cursor()
    c.execute("UPDATE products SET image_url = ? WHERE id = ?", (image_url, product_id))
    conn.commit()
    conn.close()

def get_all_blooming():
    conn = sqlite3.connect(os.path.join(DB_DIR, "shop.db"))
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT * FROM blooming ORDER BY created_at DESC")
    items = [dict(row) for row in c.fetchall()]
    conn.close()
    return items

def add_blooming(name, description, image_url):
    conn = sqlite3.connect(os.path.join(DB_DIR, "shop.db"))
    c = conn.cursor()
    c.execute("INSERT INTO blooming (name, description, image_url) VALUES (?, ?, ?)",
              (name, description, image_url))
    conn.commit()
    conn.close()

def delete_blooming(item_id):
    conn = sqlite3.connect(os.path.join(DB_DIR, "shop.db"))
    c = conn.cursor()
    c.execute("DELETE FROM blooming WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()

def add_review(username, text):
    conn = sqlite3.connect(os.path.join(DB_DIR, "reviews.db"))
    c = conn.cursor()
    c.execute("INSERT INTO reviews (username, text, status) VALUES (?, ?, 'pending')",
              (username, text))
    review_id = c.lastrowid
    conn.commit()
    conn.close()
    return review_id

def get_approved_reviews(limit=5):
    conn = sqlite3.connect(os.path.join(DB_DIR, "reviews.db"))
    c = conn.cursor()
    c.execute("SELECT username, text FROM reviews WHERE status = 'approved' ORDER BY id DESC LIMIT ?", (limit,))
    rows = c.fetchall()
    conn.close()
    return rows

def moderate_review(action, review_id):
    conn = sqlite3.connect(os.path.join(DB_DIR, "reviews.db"))
    c = conn.cursor()
    if action == 'appr':
        c.execute("UPDATE reviews SET status = 'approved' WHERE id = ?", (review_id,))
    elif action == 'rej':
        c.execute("UPDATE reviews SET status = 'rejected' WHERE id = ?", (review_id,))
    conn.commit()
    conn.close()

def toggle_product(product_id):
    conn = sqlite3.connect(os.path.join(DB_DIR, "shop.db"))
    c = conn.cursor()
    c.execute(
        "UPDATE products SET in_stock = CASE WHEN in_stock = 1 THEN 0 ELSE 1 END, "
        "stock = CASE WHEN in_stock = 1 THEN 0 ELSE stock END WHERE id = ?",
        (product_id,)
    )
    conn.commit()
    conn.close()

def reduce_stock(product_id, qty):
    conn = sqlite3.connect(os.path.join(DB_DIR, "shop.db"))
    c = conn.cursor()
    c.execute("UPDATE products SET stock = MAX(0, stock - ?) WHERE id = ?", (qty, product_id))
    conn.commit()
    conn.close()
