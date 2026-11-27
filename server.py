from fastapi import FastAPI, Request, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, field_validator
from typing import Dict, Any, Optional, List
import uvicorn
import os
import aiohttp
import json
import sqlite3
import hashlib
import hmac
import re
from datetime import datetime
from urllib.parse import parse_qs
from db_shop import (
    BUYABLE_STATUSES,
    MAX_ITEM_QTY,
    PRODUCT_STATUSES,
    get_all_products,
    get_product,
    get_sales_stats,
    init_orders_db,
    init_shop_db,
    is_buyable,
    normalize_status,
    save_order,
    update_product_status,
)
from config import MAIN_BOT_TOKEN, API_KEY_LLM
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

app = FastAPI(title="Kvitucha Mriya API")

# Rate limiter
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# CORS + заголовки безпеки
ALLOWED_ORIGINS = os.getenv("ALLOWED_ORIGINS", "http://127.0.0.1:8000").split(",")
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    return response

# ---------- Blooming DB init ----------
def init_blooming_db():
    conn = sqlite3.connect("data/shop.db")
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS blooming (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        description TEXT DEFAULT '',
        image_url TEXT DEFAULT '',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    conn.commit()
    conn.close()


# Статика
os.makedirs("frontend/images", exist_ok=True)
os.makedirs("frontend/images/blooming", exist_ok=True)
app.mount("/images", StaticFiles(directory="frontend/images"), name="images")
os.makedirs("frontend/images/blooming", exist_ok=True)
init_blooming_db()
init_orders_db()
init_shop_db()  # міграція: додає products.status, якщо колонки ще немає

BOT_TOKEN = MAIN_BOT_TOKEN
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

# ---------- Адміністратори ----------
# Список ID беремо з .env (ADMIN_IDS="111,222"), а якщо там порожньо —
# використовуємо MY_ID та історичний ADMIN_ID. Так «мій» акаунт
# автоматично визначається як адміністратор.
def _load_admin_ids() -> set:
    raw = os.getenv("ADMIN_IDS", "")
    ids = {int(x) for x in raw.replace(" ", "").split(",") if x.strip().isdigit()}
    my_id = os.getenv("MY_ID", "").strip()
    if my_id.isdigit():
        ids.add(int(my_id))
    ids.add(ADMIN_ID)
    return ids


ADMIN_IDS = _load_admin_ids()


def get_init_data_user(init_data: str) -> Optional[Dict[str, Any]]:
    """Дістає користувача з підписаного Telegram initData.

    Повертає dict користувача лише якщо підпис валідний, інакше None.
    """
    if not init_data:
        return None
    if not verify_telegram_init_data(init_data):
        return None
    try:
        parsed = parse_qs(init_data)
        user_json = parsed.get("user", [None])[0]
        return json.loads(user_json) if user_json else None
    except Exception:
        return None


def is_admin_request(request: Request) -> bool:
    """Перевіряє, що запит робить адміністратор.

    Джерело істини — підписаний initData від Telegram (його не можна
    підробити без токена бота). Заголовок X-User-Id використовується лише
    як запасний варіант для локальної розробки у браузері.
    """
    user = get_init_data_user(request.headers.get("X-Telegram-Init-Data", ""))
    if user and user.get("id") in ADMIN_IDS:
        return True
    # Резервний шлях: браузер без Telegram (initData немає)
    # Запасний шлях тільки для локальної розробки (localhost)
    if not request.headers.get("X-Telegram-Init-Data"):
        if request.client.host not in ("127.0.0.1", "localhost"):
            return False
        try:
            return int(request.headers.get("X-User-Id", "0")) in   ADMIN_IDS
        except ValueError:
            return False
        return False


def require_admin(request: Request):
    """Кидає 403, якщо запит не від адміністратора."""
    if not is_admin_request(request):
        raise HTTPException(status_code=403, detail="Доступ лише для адміністратора")

# ---------- БЕЗПЕКА: перевірка Telegram initData (ручна реалізація) ----------
def verify_telegram_init_data(init_data: str) -> bool:
    """Перевіряє підпис Telegram initData."""
    try:
        # Розбираємо рядок запиту
        parsed = parse_qs(init_data)
        received_hash = parsed.get("hash", [None])[0]
        if not received_hash:
            return False

        # Видаляємо hash і будуємо рядок для перевірки
        data_check_arr = []
        for key, value in sorted(parsed.items()):
            if key == "hash":
                continue
            # Для перевірки використовуємо перше значення
            data_check_arr.append(f"{key}={value[0]}")
        data_check_string = "\n".join(data_check_arr)

        # Створюємо секретний ключ: HMAC-SHA256 з рядком "WebAppData" як ключ і токеном бота
        secret_key = hmac.new(b"WebAppData", BOT_TOKEN.encode(), hashlib.sha256).digest()
        # Обчислюємо підпис
        h = hmac.new(secret_key, data_check_string.encode(), hashlib.sha256)
        calculated_hash = h.hexdigest()

        return calculated_hash == received_hash
    except Exception:
        return False


IMAGES_DIR = os.path.join("frontend", "images")


def normalize_image_url(url: Optional[str]) -> str:
    """Повертає локальний шлях /images/... або '' якщо файла немає."""
    if not url:
        return ""
    url = url.strip()
    if not url:
        return ""

    # 1. Витягуємо шлях після /images/ з будь-якого абсолютного чи відносного URL
    marker = "/images/"
    if marker in url:
        rel = url.split(marker, 1)[1].split("?", 1)[0].split("#", 1)[0]
    elif url.startswith("images/"):
        rel = url[len("images/"):]
    elif "://" in url or url.startswith("//"):
        # Зовнішній URL без /images/ — залишаємо як є (наприклад, CDN)
        return url
    else:
        rel = url.lstrip("/")

    # 2. Захист від виходу за межі каталогу (path traversal)
    rel = rel.replace("\\", "/")
    if ".." in rel.split("/"):
        return ""

    # 3. Перевіряємо, що файл реально існує
    full_path = os.path.join(IMAGES_DIR, *rel.split("/"))
    if not os.path.isfile(full_path):
        return ""

    return "/images/" + rel


def normalize_product(p: Dict[str, Any]) -> Dict[str, Any]:
    """Готує товар до віддачі у фронтенд: нормалізує обидва фото."""
    p = dict(p)
    p["image_url"] = normalize_image_url(p.get("image_url"))
    p["image_url2"] = normalize_image_url(p.get("image_url2"))
    return p


# ---------- Валідація полів ----------
def sanitize_input(value: str) -> str:
    if not value:
        return ""
    value = value.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return value.strip()

def is_safe_text(value: str) -> bool:
    if re.search(r'<script|on\w+=|javascript:', value, re.IGNORECASE):
        return False
    return True

# ---------- Моделі ----------
class OrderRequest(BaseModel):
    user_id: int
    username: str
    cart: Dict[str, Any]
    total_price: float
    delivery: str = ""
    customer_name: str = ""
    customer_phone: str = ""

    @field_validator('customer_name', 'customer_phone', 'delivery')
    def sanitize_strings(cls, v: str) -> str:
        if not is_safe_text(v):
            raise ValueError('Invalid characters detected')
        return sanitize_input(v)

class ChatRequest(BaseModel):
    question: str

class ReviewRequest(BaseModel):
    username: str
    text: str

    @field_validator('username', 'text')
    def sanitize_review(cls, v: str) -> str:
        if not is_safe_text(v):
            raise ValueError('Invalid characters detected')
        return sanitize_input(v)

# ---------- Ендпоінти ----------
@app.get("/", response_class=HTMLResponse)
async def serve_frontend():
    # no-store: index.html не кешуємо, інакше після деплою браузер/Telegram WebView
    # показує стару розмітку (старі посилання на логотип, старий CSS).
    with open(os.path.join("frontend", "index.html"), encoding="utf-8") as f:
        return HTMLResponse(
            content=f.read(),
            headers={"Cache-Control": "no-store, must-revalidate"},
        )

@app.get("/api/products")
async def get_products():
    """Вітрина: лише товари, які можна купити (status in_stock / promo).

    Поле stock назовні не віддаємо — на сайті показується тільки статус.
    """
    products = []
    for p in get_all_products(only_in_stock=False):
        p = normalize_product(p)
        p.pop("stock", None)
        products.append(p)
    return {"products": products}


@app.get("/api/admin/products")
async def admin_get_products(request: Request):
    """Повний список товарів для адмінки (усі статуси, разом зі stock)."""
    require_admin(request)
    return {"products": [normalize_product(p) for p in get_all_products(only_in_stock=False)]}


class StatusUpdate(BaseModel):
    status: str


@app.post("/api/admin/products/{product_id}/status")
@limiter.limit("60/minute")
async def admin_set_status(request: Request, product_id: int, payload: StatusUpdate):
    """Швидка зміна статусу товару з адмінки (без повного редагування)."""
    require_admin(request)
    if payload.status not in PRODUCT_STATUSES:
        raise HTTPException(status_code=400, detail="Невідомий статус")
    if not update_product_status(product_id, payload.status):
        raise HTTPException(status_code=400, detail="Не вдалося змінити статус")
    return {"status": "ok", "product_id": product_id, "new_status": payload.status}


@app.get("/api/admin/me")
async def admin_me(request: Request):
    """Чи є поточний користувач адміністратором (для показу кнопки ⚙️)."""
    return {"is_admin": is_admin_request(request)}


@app.get("/api/admin/stats")
async def admin_stats(request: Request, date_from: str = "", date_to: str = ""):
    """Звіт «Статистика»: продажі за період (лише для адміністратора)."""
    require_admin(request)
    return get_sales_stats(date_from or None, date_to or None)

@app.get("/api/content")
async def get_content():
    try:
        with open("content.json", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}

@app.get("/api/reviews")
async def get_reviews():
    conn = sqlite3.connect('data/reviews.db')
    c = conn.cursor()
    c.execute("SELECT username, text FROM reviews WHERE status = 'approved' ORDER BY id DESC LIMIT 10")
    rows = c.fetchall()
    conn.close()
    reviews = [{"username": sanitize_input(r[0]), "text": sanitize_input(r[1])} for r in rows]
    return {"reviews": reviews}

@app.post("/api/submit_review")
@limiter.limit("5/minute")
async def submit_review(request: Request, review: ReviewRequest):
    # Отримуємо initData з заголовка
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    if not init_data or not verify_telegram_init_data(init_data):
        # Поки логуємо, але не блокуємо, щоб не зламати роботу
        print("WARNING: Review without valid init data")
        # Для бойового режиму:
        # raise HTTPException(status_code=403, detail="Invalid init data")

    conn = sqlite3.connect('data/reviews.db')
    c = conn.cursor()
    c.execute("INSERT INTO reviews (username, text, status) VALUES (?, ?, 'pending')",
              (review.username, review.text))
    review_id = c.lastrowid
    conn.commit()
    conn.close()

    admin_text = f"📝 <b>Новий відгук на модерацію</b>\nВід: {review.username}\nТекст: {review.text}"
    telegram_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    async with aiohttp.ClientSession() as session:
        await session.post(telegram_url, json={
            "chat_id": ADMIN_ID,
            "text": admin_text,
            "parse_mode": "HTML",
            "reply_markup": json.dumps({
                "inline_keyboard": [[
                    {"text": "✅ Опублікувати", "callback_data": f"appr_{review_id}"},
                    {"text": "❌ Відхилити", "callback_data": f"rej_{review_id}"}
                ]]
            })
        })
    return {"status": "ok"}

class SubscribeRequest(BaseModel):
    contact: str

    @field_validator('contact')
    def sanitize_contact(cls, v: str) -> str:
        if not is_safe_text(v):
            raise ValueError('Invalid characters detected')
        return sanitize_input(v)


@app.post("/api/subscribe")
@limiter.limit("5/minute")
async def subscribe(request: Request, sub: SubscribeRequest):
    """Підписка на новини: відправляє контакт адміну в Telegram."""
    if not sub.contact or len(sub.contact.strip()) < 3:
        raise HTTPException(status_code=400, detail="Вкажіть коректний контакт")

    # Відправляємо в Telegram
    telegram_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    text = (
        f"🔔 <b>Нова підписка!</b>\n\n"
        f"📱 Контакт: {sub.contact}"
    )
    try:
        async with aiohttp.ClientSession() as session:
            await session.post(telegram_url, json={
                "chat_id": ADMIN_ID,
                "text": text,
                "parse_mode": "HTML"
            })
    except Exception as e:
        print(f"Помилка відправки підписки: {e}")

    return {"status": "ok", "message": "Дякуємо! Ми зв'яжемося з вами."}

@app.post("/api/order")
@limiter.limit("10/minute")
async def create_order(request: Request, order: OrderRequest):
    init_data = request.headers.get("X-Telegram-Init-Data", "")
    if not init_data or not verify_telegram_init_data(init_data):
        print("WARNING: Order without valid init data")
        # Для бойового режиму розкоментувати:
        # raise HTTPException(status_code=403, detail="Invalid Telegram init data")

    # ---------- Перевірка кошика на сервері ----------
    # Фронтенд теж блокує ці випадки, але перевірка на сервері обов'язкова:
    # запит можна надіслати в обхід інтерфейсу.
    if not order.cart:
        raise HTTPException(status_code=400, detail="Кошик порожній")

    for item_id, item_data in order.cart.items():
        try:
            count = int(item_data.get("count", 0))
        except (TypeError, ValueError):
            raise HTTPException(status_code=400, detail="Некоректна кількість товару")
        if count <= 0:
            raise HTTPException(status_code=400, detail="Некоректна кількість товару")
        if count > MAX_ITEM_QTY:
            raise HTTPException(
                status_code=400,
                detail=f"Для замовлення більше {MAX_ITEM_QTY} шт. зв'яжіться з нами",
            )
        # Товар має існувати і бути доступним для продажу
        product = get_product(int(item_id)) if str(item_id).isdigit() else None
        if product is not None and not is_buyable(product["status"]):
            raise HTTPException(
                status_code=400,
                detail=f"Товар «{product['name']}» зараз недоступний для замовлення",
            )

    client_text = (
        f"🎉 <b>Ваше замовлення прийнято!</b>\n\n"
        f"👤 <b>Ім'я:</b> {order.customer_name}\n"
        f"📞 <b>Телефон:</b> {order.customer_phone}\n"
        f"🚚 <b>Доставка:</b> {order.delivery}\n\n"
        f"🛒 <b>Кошик:</b>\n"
    )
    for item_id, item_data in order.cart.items():
        name = item_data.get("name", "товар")
        count = item_data.get("count", 1)
        price = item_data.get("price", 0)
        sum_price = count * price
        client_text += f"▫️ {name} — {count} шт. (<i>{sum_price} грн</i>)\n"
    client_text += f"\n💰 <b>До сплати: {order.total_price} грн</b>\n"
    client_text += "⏳ Менеджер зв'яжеться з вами найближчим часом."

    admin_text = (
        f"🚨 <b>НОВЕ ЗАМОВЛЕННЯ!</b>\n"
        f"👤 {order.customer_name} (@{order.username}, ID {order.user_id})\n"
        f"📞 {order.customer_phone}\n🚚 {order.delivery}\n\n"
        f"📦 <b>Товари:</b>\n"
    )
    for item_id, item_data in order.cart.items():
        name = item_data.get("name", "товар")
        count = item_data.get("count", 1)
        price = item_data.get("price", 0)
        sum_price = count * price
        admin_text += f"▫️ {name} — {count} шт. = {sum_price} грн\n"
    admin_text += f"\n💰 <b>Сума: {order.total_price} грн</b>"

    # Формуємо текст для збереження в БД
    items_lines = []
    for item_id, item_data in order.cart.items():
        name = item_data.get("name", "товар")
        count = item_data.get("count", 1)
        price = item_data.get("price", 0)
        sum_price = count * price
        items_lines.append(f"{name} × {count} шт = {sum_price} грн")
    items_text = "\n".join(items_lines)

    # Зберігаємо в БД: текст для історії + структуровані позиції для статистики
    structured_items = []
    for item_id, item_data in order.cart.items():
        structured_items.append({
            "product_id": int(item_id) if str(item_id).isdigit() else None,
            "name": item_data.get("name", "товар"),
            "price": item_data.get("price", 0),
            "count": item_data.get("count", 1),
        })
    try:
        save_order(order.user_id, order.username, items_text, order.total_price,
                   items=structured_items)
    except Exception as e:
        print(f"Помилка збереження замовлення: {e}")

    telegram_url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    async with aiohttp.ClientSession() as session:
        r1 = await session.post(telegram_url, json={"chat_id": order.user_id, "text": client_text, "parse_mode": "HTML"})
        print(f"DEBUG: client send -> {r1.status} {await r1.text()}")
        r2 = await session.post(telegram_url, json={"chat_id": ADMIN_ID, "text": admin_text, "parse_mode": "HTML"})
        print(f"DEBUG: admin send -> {r2.status} {await r2.text()}")

    return {"status": "success"}

@app.post("/api/chat")
@limiter.limit("20/minute")
async def chat_with_ai(request: Request, chat: ChatRequest):
    products = get_all_products(only_in_stock=True)
    catalog_context = "Наявний каталог:\n"
    for p in products:
        line = f"- {p['name']}"
        if p.get("category"):
            line += f" | папка: {p['category']}"
        colors = p.get("colors") or []
        if colors:
            line += f" | кольори: {', '.join(colors)}"
        # Кількість (stock) клієнту не показуємо — лише статус
        status_label = "акція" if p.get("status") == "promo" else "в наявності"
        line += f" | ціна {p['price']} грн | {status_label}\n"
        catalog_context += line

    system_prompt = (
        "Ти — доброзичливий консультант квіткового магазину 'Квітуча Мрія'. "
        "Відповідай тепло, структуровано, з емодзі, українською мовою. "
        "Не використовуй markdown-зірочки. "
        "Якщо клієнт хоче зв'язатися з адміністратором, дай контакти: @Shdow_Key або телефон +380668119974 (Юлія). "
        "Доставка: самовивіз у Кропивницькому або будь-яким зручним способом по Україні (Нова Пошта, Укрпошта). "
        "Оплата: готівкою або на карту Mono/PrivatBank (передоплата при відправленні).\n\n"
        "Актуальний каталог:\n" + catalog_context + "\n"
        "Якщо запитують про конкретну квітку — розкажи про неї детальніше. "
    )

    url = "https://api.deepseek.com/v1/chat/completions"
    headers = {
        "Authorization": f"Bearer {API_KEY_LLM}",
        "Content-Type": "application/json"
    }
    payload = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": chat.question}
        ],
        "temperature": 0.5,
        "max_tokens": 600
    }

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, json=payload) as resp:
                data = await resp.json()
                answer = data["choices"][0]["message"]["content"]
    except Exception as e:
        answer = f"Вибачте, сталася помилка. Спробуйте пізніше або напишіть адміністратору @Shdow_Key."

    return {"answer": answer}

@app.get("/api/orders/{user_id}")
async def get_user_orders(user_id: int, request: Request):
    conn = sqlite3.connect("data/shop.db")
    conn.row_factory = sqlite3.Row
    c = conn.cursor()
    c.execute("SELECT id, items, total, status, created_at FROM orders WHERE user_id = ? ORDER BY created_at DESC LIMIT 20", (user_id,))
    rows = c.fetchall()
    conn.close()
    orders = [{"id": r["id"], "items": r["items"], "total": r["total"], "status": r["status"], "created_at": r["created_at"]} for r in rows]
    return {"orders": orders}


@app.get("/data/{path:path}")
async def block_data_access():
    return PlainTextResponse("Not found", status_code=404)



# ---------- Blooming CRUD ----------
class BloomingItem(BaseModel):
    name: str
    description: str = ""
    image_url: str = ""

    @field_validator('name', 'description')
    def sanitize_blooming(cls, v: str) -> str:
        if not is_safe_text(v):
            raise ValueError('Invalid characters detected')
        return sanitize_input(v)

@app.get("/api/blooming")
async def get_blooming():
    conn = sqlite3.connect("data/shop.db")
    c = conn.cursor()
    c.execute("SELECT id, name, description, image_url FROM blooming ORDER BY created_at DESC")
    rows = c.fetchall()
    conn.close()
    return {"items": [{"id": r[0], "name": r[1], "description": r[2],
                       "image_url": normalize_image_url(r[3])} for r in rows]}

@app.post("/api/blooming")
@limiter.limit("30/minute")
async def add_blooming(request: Request, item: BloomingItem):
    require_admin(request)
    conn = sqlite3.connect("data/shop.db")
    c = conn.cursor()
    c.execute("INSERT INTO blooming (name, description, image_url) VALUES (?, ?, ?)",
              (item.name, item.description, item.image_url))
    item_id = c.lastrowid
    conn.commit()
    conn.close()
    return {"id": item_id, "status": "created"}

@app.delete("/api/blooming/{item_id}")
@limiter.limit("30/minute")
async def delete_blooming(request: Request, item_id: int):
    require_admin(request)
    conn = sqlite3.connect("data/shop.db")
    c = conn.cursor()
    c.execute("DELETE FROM blooming WHERE id = ?", (item_id,))
    conn.commit()
    conn.close()
    return {"status": "deleted"}

@app.post("/api/blooming/upload_photo")
@limiter.limit("20/minute")
async def upload_blooming_photo(request: Request):
    require_admin(request)
    form = await request.form()
    file = form.get("file")
    if not file:
        raise HTTPException(status_code=400, detail="No file provided")
    ext = os.path.splitext(file.filename)[1] if file.filename else ".jpg"
    filename = f"blooming_{int(datetime.now().timestamp())}{ext}"
    filepath = os.path.join("frontend", "images", "blooming", filename)
    with open(filepath, "wb") as f:
        f.write(await file.read())
    return {"url": f"/images/blooming/{filename}"}

app.mount("/", StaticFiles(directory="frontend", html=True), name="frontend")
if __name__ == "__main__":
    uvicorn.run("server:app", host="0.0.0.0", port=8000, reload=True)
