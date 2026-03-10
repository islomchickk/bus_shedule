import os
from pathlib import Path

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
DB_PATH = Path(__file__).parent / "schedule.db"

# Московское время (UTC+3)
TIMEZONE = "Europe/Moscow"

# Маршруты для начального парсинга
INITIAL_ROUTES = [
    {
        "name": "298",
        "direction": "A",
        "description": "Метро Саларьево 3B → ЖК Филатов Луг → Метро Саларьево 5A",
        "url": "https://kudikina.ru/msk/bus/298_2/A",
    },
]
