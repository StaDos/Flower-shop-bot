"""Робота з базою магазину (data/shop.db).

Модуль використовується веб-сервером (server.py). Тут зібрані:
  * ініціалізація таблиць і міграції;
  * читання/запис товарів (з полем status);
  * збереження замовлень у структурованому вигляді (order_items);
  * звіт «Статистика» — продажі за період.

Статуси товару (поле products.status):
  in_stock     — в наявності
  out_of_stock — немає в наявності
  promo        — акція
  in_progress  — в процесі / скоро у продажу
"""
import json
import os
import sqlite3
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

# Шлях до бази можна перевизначити (використовується в тестах).
# Рахуємо від розташування цього файлу, а не від робочої директорії процесу:
# інакше запуск із іншої папки (systemd, cron, Docker) створив би порожню
# data/shop.db поруч із процесом і «загубив» справжній каталог.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "shop.db")

PRODUCT_STATUSES = ("in_stock", "out_of_stock", "promo", "in_progress", "blooming")
BUYABLE_STATUSES = ("in_stock", "promo", "blooming")  # blooming теж можна купити

# Максимальна кількість однієї позиції в одному замовленні.
MAX_ITEM_QTY = 20


def _connect() -> sqlite3.Connection:
    """Відкриває з'єднання з базою (шлях береться з DB_PATH)."""
    # Папку data/ створюємо за потреби: після переносу на сервер її може
    # не бути, і sqlite3.connect впав би з "unable to open database file".
    os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def normalize_status(status: Optional[str]) -> str:
    """Приводить статус до одного з дозволених значень.

    Невідоме/порожнє значення трактуємо як "out_of_stock" — безпечний
    варіант: товар не можна купити, поки адміністратор не виставить статус.
    """
    value = (status or "").strip().lower()
    return value if value in PRODUCT_STATUSES else "out_of_stock"


def is_buyable(status: Optional[str]) -> bool:
    """Чи можна додати товар у кошик із таким статусом."""
    return normalize_status(status) in BUYABLE_STATUSES


# ---------------------------------------------------------------- ініціалізація
def init_orders_db():
    """Створює таблицю orders і таблицю позицій замовлень order_items."""
    conn = _connect()
    c = conn.cursor()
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
    # Структуровані позиції замовлення — потрібні для звіту «Статистика».
    # Раніше замовлення зберігалося лише текстом, з якого неможливо
    # надійно порахувати кількість і суму по кожному товару.
    c.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER,
            name TEXT NOT NULL,
            price REAL NOT NULL DEFAULT 0,
            qty INTEGER NOT NULL DEFAULT 0,
            total REAL NOT NULL DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    c.execute("CREATE INDEX IF NOT EXISTS idx_order_items_created ON order_items(created_at)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_orders_created ON orders(created_at)")
    conn.commit()
    conn.close()


def init_shop_db():
    """Створює таблицю products і додає нові колонки у старих базах."""
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT,
            price REAL NOT NULL,
            description TEXT,
            image_url TEXT,
            in_stock BOOLEAN DEFAULT 1,
            stock INTEGER DEFAULT 0,
            image_url2 TEXT DEFAULT '',
            colors TEXT DEFAULT '',
            status TEXT DEFAULT 'in_stock'
        )
    """)
    _migrate_products(cursor)
    conn.commit()
    conn.close()


def _migrate_products(cursor: sqlite3.Cursor):
    """Додає відсутні колонки в products (ідемпотентно).

    SQLite не має `ADD COLUMN IF NOT EXISTS`, тому спершу читаємо
    наявні колонки через PRAGMA table_info.
    """
    cursor.execute("PRAGMA table_info(products)")
    existing = {row[1] for row in cursor.fetchall()}

    if "colors" not in existing:
        cursor.execute("ALTER TABLE products ADD COLUMN colors TEXT DEFAULT ''")
    if "image_url2" not in existing:
        cursor.execute("ALTER TABLE products ADD COLUMN image_url2 TEXT DEFAULT ''")
    if "status" not in existing:
        # Додаємо колонку БЕЗ DEFAULT: інакше SQLite одразу заповнить усі
        # наявні рядки значенням за замовчуванням, і ми втратимо можливість
        # відрізнити «старий» запис від явно виставленого статусу.
        cursor.execute("ALTER TABLE products ADD COLUMN status TEXT")
        # Заповнюємо status для старих записів за старою колонкою in_stock:
        # in_stock = 1 -> "in_stock", інакше -> "out_of_stock".
        cursor.execute(
            "UPDATE products SET status = CASE WHEN in_stock = 1 THEN 'in_stock' ELSE 'out_of_stock' END"
        )
    else:
        # Колонка вже є — лише добиваємо порожні значення (ідемпотентно).
        cursor.execute(
            "UPDATE products SET status = CASE WHEN in_stock = 1 THEN 'in_stock' ELSE 'out_of_stock' END "
            "WHERE status IS NULL OR TRIM(status) = ''"
        )


# --------------------------------------------------------------------- товари
def _row_to_product(row: sqlite3.Row) -> Dict[str, Any]:
    """Перетворює рядок products у словник для API."""
    keys = row.keys()
    status = normalize_status(row["status"] if "status" in keys else None)
    return {
        "id": row["id"],
        "name": row["name"],
        "category": row["category"],
        "price": row["price"],
        "description": row["description"],
        "image_url": row["image_url"],
        "in_stock": bool(row["in_stock"]),
        "stock": row["stock"] if "stock" in keys else 0,
        "image_url2": row["image_url2"] if "image_url2" in keys else "",
        # Кольори зберігаються рядком "рожевий,білий" — віддаємо списком
        "colors": [c for c in (row["colors"] or "").split(",") if c] if "colors" in keys else [],
        "status": status,
    }


def get_all_products(only_in_stock: bool = True) -> List[Dict[str, Any]]:
    """Повертає товари.

    only_in_stock=True — лише ті, що можна купити (in_stock / promo).
    Фільтр робимо за status, а не за старою колонкою in_stock: саме status
    тепер керує доступністю товару на вітрині.
    """
    conn = _connect()
    cursor = conn.cursor()
    if only_in_stock:
        placeholders = ",".join("?" for _ in BUYABLE_STATUSES)
        cursor.execute(
            f"SELECT * FROM products WHERE status IN ({placeholders}) ORDER BY id",
            BUYABLE_STATUSES,
        )
    else:
        cursor.execute("SELECT * FROM products ORDER BY id")
    rows = cursor.fetchall()
    conn.close()
    return [_row_to_product(r) for r in rows]


def get_product(product_id: int) -> Optional[Dict[str, Any]]:
    """Один товар за id (або None)."""
    conn = _connect()
    row = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    conn.close()
    return _row_to_product(row) if row else None


def add_product(name, category, price, description, image_url="", stock=0,
                image_url2="", colors="", status="in_stock"):
    """Додає товар і повертає його id."""
    status = normalize_status(status)
    conn = _connect()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO products (name, category, price, description, image_url, in_stock, stock,
                              image_url2, colors, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (name, category, price, description, image_url,
          1 if status in BUYABLE_STATUSES else 0, stock, image_url2, colors, status))
    product_id = cursor.lastrowid
    conn.commit()
    conn.close()
    return product_id


def add_product_and_get_id(name, category, price, description, image_url="", stock=0,
                           image_url2="", colors="", status="in_stock"):
    """Сумісний зі старим кодом псевдонім add_product."""
    return add_product(name, category, price, description, image_url, stock,
                       image_url2, colors, status)


def update_product_image(product_id, image_url):
    conn = _connect()
    conn.execute("UPDATE products SET image_url = ? WHERE id = ?", (image_url, product_id))
    conn.commit()
    conn.close()


def update_product_status(product_id: int, status: str) -> bool:
    """Швидка зміна статусу товару (для адмінки).

    Додатково синхронізує стару колонку in_stock, щоб Telegram-бот
    (aiogram_bot) бачив ту саму доступність товару.
    Повертає False, якщо статус невідомий.
    """
    if (status or "").strip().lower() not in PRODUCT_STATUSES:
        return False
    status = status.strip().lower()
    conn = _connect()
    conn.execute(
        "UPDATE products SET status = ?, in_stock = ? WHERE id = ?",
        (status, 1 if status in BUYABLE_STATUSES else 0, product_id),
    )
    conn.commit()
    conn.close()
    return True


def toggle_stock(product_id):
    """Перемикач наявності (сумісність зі старим кодом)."""
    product = get_product(product_id)
    if not product:
        return
    new_status = "out_of_stock" if product["status"] in BUYABLE_STATUSES else "in_stock"
    update_product_status(product_id, new_status)


# ----------------------------------------------------------------- замовлення
def save_order(user_id, username, items_text, total, items=None):
    """Зберігає замовлення.

    items_text — людський текст для історії замовлень (як і раніше).
    items      — список позицій [{"product_id", "name", "price", "count"}]
                 для звіту «Статистика». Якщо не передано — звіт по цьому
                 замовленню не наповнюється.
    """
    conn = _connect()
    c = conn.cursor()
    c.execute(
        "INSERT INTO orders (user_id, username, items, total) VALUES (?, ?, ?, ?)",
        (user_id, username, items_text, total)
    )
    order_id = c.lastrowid

    for item in items or []:
        try:
            price = float(item.get("price") or 0)
            qty = int(item.get("count") or 0)
        except (TypeError, ValueError):
            continue
        if qty <= 0:
            continue
        c.execute(
            "INSERT INTO order_items (order_id, product_id, name, price, qty, total) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (order_id, item.get("product_id"), str(item.get("name") or "товар"),
             price, qty, round(price * qty, 2)),
        )

    conn.commit()
    conn.close()
    return order_id


# ------------------------------------------------------------------ статистика
def _period_bounds(date_from: Optional[str], date_to: Optional[str]):
    """Перетворює 'YYYY-MM-DD' у межі періоду (включно).

    Повертає (start, end) як рядки 'YYYY-MM-DD HH:MM:SS'.
    Якщо межі не задані — беремо останні 30 днів.
    """
    def parse(value: Optional[str]) -> Optional[datetime]:
        if not value:
            return None
        try:
            return datetime.strptime(value.strip()[:10], "%Y-%m-%d")
        except ValueError:
            return None

    start_dt = parse(date_from)
    end_dt = parse(date_to)

    if start_dt is None and end_dt is None:
        end_dt = datetime.now()
        start_dt = end_dt - timedelta(days=30)
    elif start_dt is None:
        start_dt = end_dt - timedelta(days=30)
    elif end_dt is None:
        end_dt = datetime.now()

    # Кінець періоду — кінець доби, щоб включити всі замовлення цього дня
    end_dt = end_dt.replace(hour=23, minute=59, second=59)
    return start_dt.strftime("%Y-%m-%d %H:%M:%S"), end_dt.strftime("%Y-%m-%d %H:%M:%S")


def get_sales_stats(date_from: Optional[str] = None, date_to: Optional[str] = None) -> Dict[str, Any]:
    """Звіт: скільки штук і на яку суму продано за період.

    Повертає:
      {
        "date_from": "YYYY-MM-DD", "date_to": "YYYY-MM-DD",
        "rows": [{"name", "qty", "total"}],   # відсортовано за сумою
        "total_qty": int, "total_sum": float, "orders_count": int
      }
    """
    start, end = _period_bounds(date_from, date_to)
    conn = _connect()
    rows = conn.execute(
        "SELECT name, SUM(qty) AS qty, SUM(total) AS total "
        "FROM order_items WHERE created_at BETWEEN ? AND ? "
        "GROUP BY name ORDER BY total DESC, qty DESC",
        (start, end),
    ).fetchall()
    orders_count = conn.execute(
        "SELECT COUNT(*) FROM orders WHERE created_at BETWEEN ? AND ?", (start, end)
    ).fetchone()[0]
    conn.close()

    result_rows = [
        {"name": r["name"], "qty": int(r["qty"] or 0), "total": round(float(r["total"] or 0), 2)}
        for r in rows
    ]
    return {
        "date_from": start[:10],
        "date_to": end[:10],
        "rows": result_rows,
        "total_qty": sum(r["qty"] for r in result_rows),
        "total_sum": round(sum(r["total"] for r in result_rows), 2),
        "orders_count": orders_count,
    }


if __name__ == "__main__":
    init_shop_db()
    init_orders_db()
    print("✅ База shop.db успішно створена!")
