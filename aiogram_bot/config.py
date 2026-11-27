import os
from dotenv import load_dotenv

# Завантажуємо .env із батьківської папки
load_dotenv(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), '.env'))

MAIN_BOT_TOKEN = os.getenv("MAIN_BOT_TOKEN")
API_KEY_LLM = os.getenv("API_KEY_LLM")
ADMIN_IDS = [int(id) for id in os.getenv("ADMIN_IDS", "").split(",") if id]
