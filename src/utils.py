
from datetime import datetime

import json



def parse_datetime(datetime_str: str) -> datetime:
    """Парсит строку с датой и временем"""
    try:
        return datetime.strptime(datetime_str, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        raise ValueError(f"Неверный формат даты: {datetime_str}. Ожидается: YYYY-MM-DD HH:MM:SS")


def get_greeting_by_time(datetime_obj: datetime) -> str:
    """Возвращает приветствие в зависимости от времени суток"""
    hour = datetime_obj.hour

    if 5 <= hour < 12:
        return "Доброе утро"
    elif 12 <= hour < 17:
        return "Добрый день"
    elif 17 <= hour < 23:
        return "Добрый вечер"
    else:
        return "Доброй ночи"


def format_date_for_display(date_obj: datetime) -> str:
    """Форматирует дату для отображения"""
    return date_obj.strftime("%d.%m.%Y")


def load_user_settings(filepath: str = "user_settings.json") -> dict:
    """Загружает пользовательские настройки"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        # Возвращаем настройки по умолчанию
        return {
            "user_currencies": ["USD", "EUR"],
            "user_stocks": ["AAPL", "AMZN", "GOOGL", "MSFT", "TSLA"]
        }
