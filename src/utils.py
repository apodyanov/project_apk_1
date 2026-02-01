import json
from datetime import datetime
from typing import Any, Dict

import pandas as pd


def load_user_settings(filepath: str = "user_settings.json") -> Dict[str, Any]:
    """Загружает пользовательские настройки"""
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            settings = json.load(f)
    except FileNotFoundError:
        # Файл не найден - используем настройки по умолчанию
        return {
            "user_currencies": ["USD", "EUR"],
            "user_stocks": ["AAPL", "AMZN", "GOOGL", "MSFT", "TSLA"]
        }
    except json.JSONDecodeError as error:
        # Ошибка формата JSON
        raise ValueError(f"Ошибка парсинга JSON в файле {filepath}: {error}")

    # Валидация структуры настроек
    if not isinstance(settings, dict):
        raise ValueError(f"Настройки должны быть словарем, получено: {type(settings)}")

    # Проверяем наличие необходимых полей
    if "user_currencies" not in settings:
        settings["user_currencies"] = ["USD", "EUR"]

    if "user_stocks" not in settings:
        settings["user_stocks"] = ["AAPL", "AMZN", "GOOGL", "MSFT", "TSLA"]

    return settings


def parse_datetime(datetime_str: str) -> datetime:
    """Парсит строку с датой и временем"""
    # Пробуем несколько форматов
    formats = [
        "%Y-%m-%d %H:%M:%S",  # 2024-12-02 15:30:00
        "%d-%m-%Y %H:%M:%S",  # 02-12-2024 15:30:00
        "%Y.%m.%d %H:%M:%S",  # 2024.12.02 15:30:00
        "%d.%m.%Y %H:%M:%S",  # 02.12.2024 15:30:00
    ]

    for fmt in formats:
        try:
            return datetime.strptime(datetime_str, fmt)
        except ValueError:
            continue

    # Если ни один формат не подошел
    raise ValueError(
        f"Неверный формат даты: {datetime_str}. "
        f"Допустимые форматы: YYYY-MM-DD HH:MM:SS, DD-MM-YYYY HH:MM:SS"
    )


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


def format_date_for_display(date_obj) -> str:
    """
    Форматирует дату для отображения.
    Принимает: datetime, pd. Timestamp, str или другие типы.
    """
    if date_obj is None:
        return ""

    # Если это pandas Timestamp
    if isinstance(date_obj, pd.Timestamp):
        return date_obj.strftime("%d.%m.%Y")

    # Если это datetime
    if isinstance(date_obj, datetime):
        return date_obj.strftime("%d.%m.%Y")

    # Если это что-то другое, пробуем преобразовать
    parsed_date = pd.to_datetime(date_obj, errors='coerce')
    if pd.isna(parsed_date):
        return str(date_obj)

    return parsed_date.strftime("%d.%m.%Y")


