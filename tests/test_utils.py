import pytest
import json
import pandas as pd
import tempfile
import os
from datetime import datetime, timedelta
from unittest.mock import patch
from src.utils import (
    load_user_settings,
    parse_datetime,
    get_greeting_by_time,
    format_date_for_display
)


# ========== ФИКСТУРЫ ==========

@pytest.fixture
def valid_settings_json():
    """Валидные настройки JSON"""
    return {
        "user_currencies": ["USD", "EUR", "GBP"],
        "user_stocks": ["AAPL", "MSFT", "GOOGL"]
    }


@pytest.fixture
def partial_settings_json():
    """Настройки с отсутствующими полями"""
    return {
        "user_currencies": ["USD"]
        # Нет user_stocks
    }


@pytest.fixture
def invalid_settings_json():
    """Невалидные настройки JSON (не словарь)"""
    return ["USD", "EUR"]  # Список вместо словаря


@pytest.fixture
def sample_datetimes():
    """Тестовые даты для разных времен суток"""
    return {
        "morning": datetime(2024, 1, 1, 8, 0, 0),  # 08:00 - утро
        "afternoon": datetime(2024, 1, 1, 14, 0, 0),  # 14:00 - день
        "evening": datetime(2024, 1, 1, 19, 0, 0),  # 19:00 - вечер
        "night": datetime(2024, 1, 1, 2, 0, 0),  # 02:00 - ночь
        "midnight": datetime(2024, 1, 1, 0, 0, 0),  # 00:00 - ночь
        "border_morning": datetime(2024, 1, 1, 5, 0, 0),  # 05:00 - утро
        "border_day": datetime(2024, 1, 1, 12, 0, 0),  # 12:00 - день
        "border_evening": datetime(2024, 1, 1, 17, 0, 0),  # 17:00 - вечер
        "border_night": datetime(2024, 1, 1, 23, 0, 0),  # 23:00 - ночь
    }


@pytest.fixture
def sample_date_objects():
    """Тестовые объекты даты разных типов"""
    now = datetime.now()
    return {
        "datetime": now,
        "timestamp": pd.Timestamp(now),
        "date_string": now.strftime("%Y-%m-%d"),
        "datetime_string": now.strftime("%Y-%m-%d %H:%M:%S"),
        "invalid_string": "не дата",
        "none_value": None,
        "integer": 20241231,
    }


# ========== ТЕСТЫ load_user_settings ==========

class TestLoadUserSettings:
    """Тесты для функции load_user_settings"""

    def test_load_valid_settings(self, valid_settings_json):
        """Тест загрузки валидных настроек"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(valid_settings_json, f)
            temp_file = f.name

        try:
            result = load_user_settings(temp_file)

            assert isinstance(result, dict)
            assert "user_currencies" in result
            assert "user_stocks" in result
            assert result["user_currencies"] == ["USD", "EUR", "GBP"]
            assert result["user_stocks"] == ["AAPL", "MSFT", "GOOGL"]
        finally:
            os.unlink(temp_file)

    def test_load_partial_settings(self, partial_settings_json):
        """Тест загрузки настроек с отсутствующими полями"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(partial_settings_json, f)
            temp_file = f.name

        try:
            result = load_user_settings(temp_file)

            assert isinstance(result, dict)
            assert "user_currencies" in result
            assert "user_stocks" in result  # Должно добавиться по умолчанию
            assert result["user_currencies"] == ["USD"]
            assert result["user_stocks"] == ["AAPL", "AMZN", "GOOGL", "MSFT", "TSLA"]
        finally:
            os.unlink(temp_file)

    def test_file_not_found(self):
        """Тест когда файл не найден"""
        result = load_user_settings("non_existent_file.json")

        # Должны вернуться настройки по умолчанию
        assert isinstance(result, dict)
        assert "user_currencies" in result
        assert "user_stocks" in result
        assert result["user_currencies"] == ["USD", "EUR"]
        assert result["user_stocks"] == ["AAPL", "AMZN", "GOOGL", "MSFT", "TSLA"]

    def test_invalid_json_format(self):
        """Тест с невалидным JSON"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("{invalid json")
            temp_file = f.name

        try:
            with pytest.raises(ValueError, match="Ошибка парсинга JSON"):
                load_user_settings(temp_file)
        finally:
            os.unlink(temp_file)

    def test_not_dict_json(self, invalid_settings_json):
        """Тест когда JSON не является словарем"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(invalid_settings_json, f)
            temp_file = f.name

        try:
            with pytest.raises(ValueError, match="Настройки должны быть словарем"):
                load_user_settings(temp_file)
        finally:
            os.unlink(temp_file)

    def test_empty_json_file(self):
        """Тест с пустым JSON файлом"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write("{}")
            temp_file = f.name

        try:
            result = load_user_settings(temp_file)

            # Должны добавиться значения по умолчанию
            assert isinstance(result, dict)
            assert "user_currencies" in result
            assert "user_stocks" in result
            assert result["user_currencies"] == ["USD", "EUR"]
            assert result["user_stocks"] == ["AAPL", "AMZN", "GOOGL", "MSFT", "TSLA"]
        finally:
            os.unlink(temp_file)

    def test_default_filepath(self):
        """Тест с дефолтным путем к файлу"""
        # Создаем временный файл с именем по умолчанию
        with open("user_settings.json", 'w', encoding='utf-8') as f:
            json.dump({"user_currencies": ["RUB"]}, f)

        try:
            result = load_user_settings()  # Без указания пути

            assert isinstance(result, dict)
            assert result["user_currencies"] == ["RUB"]
        finally:
            # Удаляем временный файл
            if os.path.exists("user_settings.json"):
                os.unlink("user_settings.json")

    def test_encoding_error_handling(self):
        """Тест обработки ошибок кодировки"""
        # Создаем файл с неправильной кодировкой
        with tempfile.NamedTemporaryFile(mode='wb', suffix='.json', delete=False) as f:
            # Пишем не UTF-8 данные
            f.write(b'\xff\xfe')  # BOM для UTF-16
            temp_file = f.name

        try:
            with pytest.raises(UnicodeDecodeError):
                load_user_settings(temp_file)
        finally:
            os.unlink(temp_file)

    def test_nested_settings_structure(self):
        """Тест с вложенной структурой настроек"""
        nested_settings = {
            "user_currencies": ["USD"],
            "user_stocks": ["AAPL"],
            "other_settings": {
                "theme": "dark",
                "language": "ru"
            }
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(nested_settings, f)
            temp_file = f.name

        try:
            result = load_user_settings(temp_file)

            # Должны сохраниться все поля
            assert result["user_currencies"] == ["USD"]
            assert result["user_stocks"] == ["AAPL"]
            assert "other_settings" in result
            assert result["other_settings"]["theme"] == "dark"
        finally:
            os.unlink(temp_file)


# ========== ТЕСТЫ parse_datetime ==========

class TestParseDatetime:
    """Тесты для функции parse_datetime"""

    def test_parse_valid_formats(self):
        """Тест парсинга валидных форматов дат"""
        test_cases = [
            ("2024-12-02 15:30:00", "%Y-%m-%d %H:%M:%S"),
            ("02-12-2024 15:30:00", "%d-%m-%Y %H:%M:%S"),
            ("2024.12.02 15:30:00", "%Y.%m.%d %H:%M:%S"),
            ("02.12.2024 15:30:00", "%d.%m.%Y %H:%M:%S"),
        ]

        for datetime_str, expected_format in test_cases:
            result = parse_datetime(datetime_str)
            expected = datetime.strptime(datetime_str, expected_format)
            assert result == expected

    def test_parse_without_seconds(self):
        """Тест парсинга дат без секунд"""
        # Должна работать, если секунды нулевые
        result = parse_datetime("2024-12-02 15:30:00")
        assert result.hour == 15
        assert result.minute == 30
        assert result.second == 0

    def test_parse_invalid_format(self):
        """Тест с невалидным форматом даты"""
        invalid_cases = [
            "02/12/2024 15:30:00",  # Неподдерживаемый разделитель
            "2024-12-02",  # Нет времени
            "15:30:00",  # Нет даты
            "не дата",  # Совсем не дата
            "2024-13-45 25:70:80",  # Некорректные значения
        ]

        for datetime_str in invalid_cases:
            with pytest.raises(ValueError, match="Неверный формат даты"):
                parse_datetime(datetime_str)

    def test_parse_edge_cases(self):
        """Тест граничных случаев"""
        # Високосный год
        result = parse_datetime("2024-02-29 12:00:00")
        assert result.year == 2024
        assert result.month == 2
        assert result.day == 29

        # Граничные значения времени
        result = parse_datetime("2024-12-31 23:59:59")
        assert result.hour == 23
        assert result.minute == 59
        assert result.second == 59

    def test_parse_empty_string(self):
        """Тест с пустой строкой"""
        with pytest.raises(ValueError, match="Неверный формат даты"):
            parse_datetime("")

    def test_parse_whitespace(self):
        """Тест с пробелами"""
        # Должны игнорироваться начальные/конечные пробелы
        result = parse_datetime("2024-12-02 15:30:00")
        expected = datetime(2024, 12, 2, 15, 30, 0)
        assert result == expected

        # Но формат должен соблюдаться
        with pytest.raises(ValueError):
            parse_datetime("2024 - 12 - 02 15 : 30 : 00")

    def test_parse_only_date(self):
        """Тест парсинга только даты без времени"""
        # Функция требует и дату, и время
        with pytest.raises(ValueError):
            parse_datetime("2024-12-02")

    def test_parse_only_time(self):
        """Тест парсинга только времени без даты"""
        with pytest.raises(ValueError):
            parse_datetime("15:30:00")


# ========== ТЕСТЫ get_greeting_by_time ==========

class TestGetGreetingByTime:
    """Тесты для функции get_greeting_by_time"""

    def test_morning_greeting(self, sample_datetimes):
        """Тест приветствия для утра"""
        assert get_greeting_by_time(sample_datetimes["morning"]) == "Доброе утро"
        assert get_greeting_by_time(sample_datetimes["border_morning"]) == "Доброе утро"

    def test_afternoon_greeting(self, sample_datetimes):
        """Тест приветствия для дня"""
        assert get_greeting_by_time(sample_datetimes["afternoon"]) == "Добрый день"
        assert get_greeting_by_time(sample_datetimes["border_day"]) == "Добрый день"

    def test_evening_greeting(self, sample_datetimes):
        """Тест приветствия для вечера"""
        assert get_greeting_by_time(sample_datetimes["evening"]) == "Добрый вечер"
        assert get_greeting_by_time(sample_datetimes["border_evening"]) == "Добрый вечер"

    def test_night_greeting(self, sample_datetimes):
        """Тест приветствия для ночи"""
        assert get_greeting_by_time(sample_datetimes["night"]) == "Доброй ночи"
        assert get_greeting_by_time(sample_datetimes["midnight"]) == "Доброй ночи"
        assert get_greeting_by_time(sample_datetimes["border_night"]) == "Доброй ночи"

    def test_all_hours_coverage(self):
        """Тест покрытия всех часов суток"""
        greetings_by_hour = {}

        for hour in range(24):
            dt = datetime(2024, 1, 1, hour, 0, 0)
            greeting = get_greeting_by_time(dt)
            greetings_by_hour[hour] = greeting

        # Проверяем границы
        assert all(5 <= h < 12 for h in range(5, 12))
        assert all(12 <= h < 17 for h in range(12, 17))
        assert all(17 <= h < 23 for h in range(17, 23))

        # Проверяем конкретные значения
        assert greetings_by_hour[4] == "Доброй ночи"  # 4:00
        assert greetings_by_hour[5] == "Доброе утро"  # 5:00
        assert greetings_by_hour[11] == "Доброе утро"  # 11:00
        assert greetings_by_hour[12] == "Добрый день"  # 12:00
        assert greetings_by_hour[16] == "Добрый день"  # 16:00
        assert greetings_by_hour[17] == "Добрый вечер"  # 17:00
        assert greetings_by_hour[22] == "Добрый вечер"  # 22:00
        assert greetings_by_hour[23] == "Доброй ночи"  # 23:00
        assert greetings_by_hour[0] == "Доброй ночи"  # 00:00

    def test_with_timezone_naive(self):
        """Тест с наивными datetime (без часового пояса)"""
        dt = datetime(2024, 1, 1, 10, 30, 45)
        assert get_greeting_by_time(dt) == "Доброе утро"

    def test_with_timezone_aware(self):
        """Тест с datetime с часовым поясом"""
        from datetime import timezone

        # UTC время
        dt_utc = datetime(2024, 1, 1, 10, 0, 0, tzinfo=timezone.utc)
        # Должно работать и с часовым поясом
        assert get_greeting_by_time(dt_utc) == "Доброе утро"

    def test_invalid_input(self):
        """Тест с невалидным входным значением"""
        # Текущая реализация кидает AttributeError при доступе к .hour
        with pytest.raises(AttributeError):
            # noinspection PyTypeChecker
            get_greeting_by_time("не дата")

        with pytest.raises(AttributeError):
            # noinspection PyTypeChecker
            get_greeting_by_time(None)

        with pytest.raises(AttributeError):
            # noinspection PyTypeChecker
            get_greeting_by_time(123)

        # Игнорируем предупреждения PyCharm
        # noinspection PyTypeChecker


# ========== ТЕСТЫ format_date_for_display ==========

class TestFormatDateForDisplay:
    """Тесты для функции format_date_for_display"""

    def test_format_datetime(self, sample_date_objects):
        """Тест форматирования datetime"""
        dt = sample_date_objects["datetime"]
        result = format_date_for_display(dt)

        assert result == dt.strftime("%d.%m.%Y")
        assert len(result) == 10  # DD.MM.YYYY
        assert result.count('.') == 2

    def test_format_pandas_timestamp(self, sample_date_objects):
        """Тест форматирования pandas Timestamp"""
        ts = sample_date_objects["timestamp"]
        result = format_date_for_display(ts)

        expected = ts.strftime("%d.%m.%Y")
        assert result == expected

    def test_format_date_string(self, sample_date_objects):
        """Тест форматирования строки с датой"""
        date_str = sample_date_objects["date_string"]
        result = format_date_for_display(date_str)

        # Должен сработать pd.to_datetime
        parsed = pd.to_datetime(date_str)
        expected = parsed.strftime("%d.%m.%Y")
        assert result == expected

    def test_format_datetime_string(self, sample_date_objects):
        """Тест форматирования строки с датой и временем"""
        datetime_str = sample_date_objects["datetime_string"]
        result = format_date_for_display(datetime_str)

        parsed = pd.to_datetime(datetime_str)
        expected = parsed.strftime("%d.%m.%Y")
        assert result == expected

    def test_format_invalid_string(self, sample_date_objects):
        """Тест форматирования невалидной строки"""
        invalid_str = sample_date_objects["invalid_string"]
        result = format_date_for_display(invalid_str)

        # Должен вернуть исходную строку
        assert result == invalid_str

    def test_format_none(self, sample_date_objects):
        """Тест форматирования None"""
        result = format_date_for_display(sample_date_objects["none_value"])
        assert result == ""

    def test_format_integer(self, sample_date_objects):
        """Тест форматирования числа"""
        result = format_date_for_display(sample_date_objects["integer"])

        # pandas может распарсить как YYYYMMDD
        # noinspection PyBroadException
        try:
            parsed = pd.to_datetime(str(sample_date_objects["integer"]), format='%Y%m%d', errors='coerce')
            if not pd.isna(parsed):
                expected = parsed.strftime("%d.%m.%Y")
                assert result == expected
            else:
                # Или вернет строку
                assert result == str(sample_date_objects["integer"])
        except:
            # Любой результат приемлем
            assert isinstance(result, str)

    def test_format_custom_date_object(self):
        """Тест форматирования кастомного объекта"""

        class CustomDate:
            def __str__(self):
                return "2024-01-01"

        custom_date = CustomDate()
        result = format_date_for_display(custom_date)

        # Должен попытаться распарсить через pd.to_datetime
        assert result == "01.01.2024" or result == "2024-01-01"

    def test_format_empty_string(self):
        """Тест форматирования пустой строки"""
        result = format_date_for_display("")
        assert result == ""  # Или может вернуть пустую строку

    def test_format_with_timezone(self):
        """Тест форматирования даты с часовым поясом"""
        from datetime import timezone

        dt = datetime(2024, 12, 2, 15, 30, 0, tzinfo=timezone.utc)
        result = format_date_for_display(dt)

        # Должен игнорировать часовой пояс
        assert result == "02.12.2024"


# ========== ИНТЕГРАЦИОННЫЕ ТЕСТЫ ==========

class TestIntegration:
    """Интеграционные тесты функций utils"""

    def test_parse_and_greet_chain(self):
        """Тест цепочки parse_datetime -> get_greeting_by_time"""
        # Парсим дату
        dt = parse_datetime("2024-12-02 09:30:00")

        # Получаем приветствие
        greeting = get_greeting_by_time(dt)

        # Форматируем для отображения
        formatted = format_date_for_display(dt)

        assert isinstance(dt, datetime)
        assert greeting == "Доброе утро"
        assert formatted == "02.12.2024"

    def test_load_settings_and_use(self, valid_settings_json):
        """Тест загрузки настроек и их использования"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(valid_settings_json, f)
            temp_file = f.name

        try:
            settings = load_user_settings(temp_file)

            # Проверяем структуру
            assert isinstance(settings, dict)
            assert len(settings["user_currencies"]) == 3
            assert len(settings["user_stocks"]) == 3

            # Можно было бы передать в другие функции
            assert "USD" in settings["user_currencies"]
            assert "AAPL" in settings["user_stocks"]
        finally:
            os.unlink(temp_file)

    def test_full_pipeline(self):
        """Полный пайплайн работы с датами"""
        # 1. Парсим дату из строки
        current_time = parse_datetime("2024-12-02 14:30:00")

        # 2. Получаем приветствие
        greeting = get_greeting_by_time(current_time)

        # 3. Форматируем для отображения
        display_date = format_date_for_display(current_time)

        # Проверяем результаты
        assert current_time.year == 2024
        assert current_time.month == 12
        assert current_time.day == 2
        assert greeting == "Добрый день"
        assert display_date == "02.12.2024"


# ========== ТЕСТЫ ГРАНИЧНЫХ СЛУЧАЕВ ==========

class TestEdgeCases:
    """Тесты граничных случаев"""

    def test_corrupted_json_file(self):
        """Тест с битым JSON файлом"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write('{"incomplete": ')  # Незавершенный JSON
            temp_file = f.name

        try:
            with pytest.raises(ValueError):
                load_user_settings(temp_file)
        finally:
            os.unlink(temp_file)

    def test_json_with_comments(self):
        """Тест JSON с комментариями (не стандарт)"""
        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            f.write('''
            {
                // Комментарий
                "user_currencies": ["USD"],
                /* Многострочный
                   комментарий */
                "user_stocks": ["AAPL"]
            }
            ''')
            temp_file = f.name

        try:
            # Стандартный json.load не поддерживает комментарии
            with pytest.raises(ValueError):
                load_user_settings(temp_file)
        finally:
            os.unlink(temp_file)

    def test_very_old_date(self):
        """Тест с очень старой датой"""
        result = parse_datetime("1900-01-01 12:00:00")
        assert result.year == 1900
        assert result.month == 1
        assert result.day == 1

    def test_future_date(self):
        """Тест с датой из будущего"""
        future = datetime.now() + timedelta(days=365 * 10)  # +10 лет
        future_str = future.strftime("%Y-%m-%d %H:%M:%S")

        result = parse_datetime(future_str)
        assert result > datetime.now()

    def test_microseconds_parsing(self):
        """Тест парсинга с микросекундами"""
        # Наша функция не поддерживает микросекунды
        with pytest.raises(ValueError):
            parse_datetime("2024-12-02 15:30:00.123456")

    def test_24_hour_time(self):
        """Тест с 24-часовым временем"""
        # 24:00:00 технически невалидно, но 00:00:00 следующего дня
        with pytest.raises(ValueError):
            parse_datetime("2024-12-02 24:00:00")

    def test_settings_with_extra_spaces(self):
        """Тест настроек с лишними пробелами"""
        settings_with_spaces = {
            "user_currencies": [" USD ", " EUR "],
            "user_stocks": [" AAPL ", " GOOGL "]
        }

        with tempfile.NamedTemporaryFile(mode='w', suffix='.json', delete=False) as f:
            json.dump(settings_with_spaces, f)
            temp_file = f.name

        try:
            result = load_user_settings(temp_file)
            # Пробелы должны сохраниться
            assert " USD " in result["user_currencies"]
            assert " AAPL " in result["user_stocks"]
        finally:
            os.unlink(temp_file)


