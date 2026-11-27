import os
from dotenv import load_dotenv

load_dotenv()


def _env_int(name: str, default: int = 0) -> int:
    """Безпечно читає ціле число з оточення.

    Раніше `int(os.getenv(...))` падав з TypeError, якщо змінна не задана
    в .env — сервер не міг навіть стартувати. Тепер відсутнє/некоректне
    значення дає default, а не крашить застосунок.
    """
    raw = (os.getenv(name) or "").strip()
    try:
        return int(raw)
    except ValueError:
        return default


MAIN_BOT_TOKEN = os.getenv('MAIN_BOT_TOKEN')
MODERATOR_BOT_TOKEN = os.getenv('MODERATOR_BOT_TOKEN')
MESSAGE_BOT_TOKEN = os.getenv('MESSAGE_BOT_TOKEN')


API_KEY_LLM = os.getenv('API_KEY_LLM')
API_KEY = os.getenv('API_KEY')

MY_ID = _env_int('MY_ID')
CHANNEL_ID = _env_int('CHANNEL_ID')
MAIN_CHANNEL_ID = _env_int('MAIN_CHANNEL_ID')
