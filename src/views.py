import pandas as pd
from datetime import datetime
import requests
from typing import List, Dict, Any
import os
from dotenv import load_dotenv

from src.services import TransactionServices
from src.utils import load_user_settings, format_date_for_display

load_dotenv()

class DataService:
    def __init__(self):
        self.excel_path = "data/operations.xlsx"
        self.settings = load_user_settings()
        self.transaction_services = TransactionServices()

    def read_excel_data(self) -> pd.DataFrame:
        """Читает данные из Excel файла"""
        try:
            df = pd.read_excel(self.excel_path)

            # Преобразуем дату операции
            if 'Дата операции' in df.columns:
                df['Дата операции'] = pd.to_datetime(
                    df['Дата операции'],
                    format='%d.%m.%Y %H:%M:%S',
                    errors='coerce'
                )

            # Преобразуем числовые колонки
            if 'Сумма операции' in df.columns:
                # Заменяем запятые на точки и конвертируем в числа
                df['Сумма операции'] = pd.to_numeric(
                    df['Сумма операции'].astype(str).str.replace(',', '.'),
                    errors='coerce'
                )

            return df

        except FileNotFoundError:
            raise FileNotFoundError(f"Файл {self.excel_path} не найден")
        except Exception as e:
            raise ValueError(f"Ошибка чтения Excel файла {self.excel_path}: {e}")


    @staticmethod
    def filter_data_by_month(df: pd.DataFrame, target_date: datetime) -> pd.DataFrame:
        """Фильтрует данные по месяцу"""
        if df.empty or 'Дата операции' not in df.columns:
            return pd.DataFrame()

        # Начало месяца
        start_of_month = target_date.replace(
            day=1, hour=0, minute=0, second=0, microsecond=0
        )

        # Фильтрация
        mask = (df['Дата операции'] >= pd.Timestamp(start_of_month)) & \
               (df['Дата операции'] <= pd.Timestamp(target_date))

        return df.loc[mask].copy()


    @staticmethod
    def calculate_card_statistics(df: pd.DataFrame) -> List[Dict]:
        """Рассчитывает статистику по картам"""
        if df.empty or 'Номер карты' not in df.columns or 'Сумма операции' not in df.columns:
            return []

        stats = []

        for card_mask in df['Номер карты'].dropna().unique():
            card_data = df[df['Номер карты'] == card_mask]

            # Сумма операций (отрицательные - это расходы)
            total_spent = card_data['Сумма операции'].sum()

            # Для кэшбэка берем только расходы (отрицательные суммы)
            # ИЛИ абсолютное значение расходов
            expenses = card_data[card_data['Сумма операции'] < 0]['Сумма операции'].sum()
            cashback_amount = abs(expenses) / 100  # 1 рубль на каждые 100 рублей расходов

            # Извлекаем последние 4 цифры
            if isinstance(card_mask, str):
                digits = card_mask.replace('*', '')
                last_digits = digits[-4:] if len(digits) >= 4 else digits
            else:
                last_digits = str(card_mask)[-4:]

            stats.append({
                "last_digits": last_digits,
                "total_spent": round(abs(total_spent), 2),  # Общая сумма операций по модулю
                "cashback": round(cashback_amount, 2)  # Кэшбэк только от расходов
            })

        return stats


    @staticmethod
    def get_top_transactions(df: pd.DataFrame, n: int = 5) -> List[Dict]:
        """Возвращает топ-N транзакций по абсолютной сумме"""
        if df.empty or 'Сумма операции' not in df.columns:
            return []

        # Создаем копию с абсолютными значениями
        df_sorted = df.copy()
        df_sorted['abs_amount'] = df_sorted['Сумма операции'].abs()

        # Берем топ-N
        top_df = df_sorted.nlargest(n, 'abs_amount')

        transactions = []
        for _, row in top_df.iterrows():
            transactions.append({
                "date": format_date_for_display(row.get('Дата операции', '')),
                "amount": round(row['Сумма операции'], 2),
                "category": row.get('Категория', 'Не указана'),
                "description": row.get('Описание', '')
            })

        return transactions


    def get_currency_rates(self) -> List[Dict]:
        """Получает курсы валют из внешнего API"""
        currencies = self.settings.get('user_currencies', ['USD', 'EUR'])
        rates = []

        api_key = os.getenv("CURRENCY_API_KEY")
        if not api_key:
            raise ValueError("CURRENCY_API_KEY не найден в .env файле")

        for currency in currencies:
            try:
                url = f"https://api.apilayer.com/exchangerates_data/latest?base={currency}&symbols=RUB"
                headers = {"apikey": api_key}

                response = requests.get(url, headers=headers, timeout=10)
                data = response.json()

                if data.get("success"):
                    rub_rate = data.get("rates", {}).get("RUB", 0.0)
                    rates.append({
                        "currency": currency,
                        "rate": round(rub_rate, 2)
                    })
                else:
                    rates.append({
                        "currency": currency,
                        "rate": 0.0
                    })

            except Exception as e:
                print(f"Ошибка получения курса для {currency}: {e}")
                rates.append({
                    "currency": currency,
                    "rate": 0.0
                })

        return rates


    def get_stock_prices(self) -> List[Dict]:
        """Получает цены акций из внешнего API"""
        stocks = self.settings.get('user_stocks', [])
        prices = []

        api_key = os.getenv('STOCK_API_KEY')

        for stock in stocks:
            try:
                if api_key:
                    # Alpha Vantage
                    url = "https://www.alphavantage.co/query"
                    params = {
                        "function": "GLOBAL_QUOTE",
                        "symbol": stock,
                        "apikey": api_key
                    }

                    response = requests.get(url, params=params, timeout=10)
                    response.raise_for_status()  # Проверяем HTTP ошибки

                    data = response.json()
                    quote = data.get("Global Quote", {})
                    price_str = quote.get("05. price", "0.0")

                    if price_str == "0.0" and "Note" in data:
                        # Превышен лимит API
                        raise requests.exceptions.HTTPError("API limit exceeded")

                    price = round(float(price_str), 2)

                else:
                    # Yahoo Finance
                    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{stock}"
                    headers = {"User-Agent": "Mozilla/5.0"}

                    response = requests.get(url, headers=headers, timeout=5)
                    response.raise_for_status()

                    data = response.json()

                    # Проверяем структуру ответа
                    if "chart" not in data or "result" not in data["chart"]:
                        raise ValueError("Invalid response structure from Yahoo Finance")

                    price = round(data["chart"]["result"][0]["meta"]["regularMarketPrice"], 2)

                prices.append({
                    "stock": stock,
                    "price": price
                })

            except requests.exceptions.Timeout:
                print(f"⚠️ Таймаут при получении цены акции {stock}")
                prices.append({
                    "stock": stock,
                    "price": self._get_mock_stock_price(stock)
                })

            except requests.exceptions.ConnectionError:
                print(f"⚠️ Ошибка соединения для акции {stock}")
                prices.append({
                    "stock": stock,
                    "price": self._get_mock_stock_price(stock)
                })

            except requests.exceptions.HTTPError as e:
                print(f"⚠️ HTTP ошибка для акции {stock}: {e}")
                prices.append({
                    "stock": stock,
                    "price": self._get_mock_stock_price(stock)
                })

            except (KeyError, ValueError, IndexError) as e:
                print(f"⚠️ Ошибка данных для акции {stock}: {e}")
                prices.append({
                    "stock": stock,
                    "price": self._get_mock_stock_price(stock)
                })

            except Exception as e:
                # Для действительно неожиданных ошибок
                print(f"⚠️ Неожиданная ошибка для акции {stock}: {e}")
                prices.append({
                    "stock": stock,
                    "price": self._get_mock_stock_price(stock)
                })

        return prices


    @staticmethod
    def _get_mock_stock_price(stock: str) -> float:
        """Мок-данные для акций"""
        mock_prices = {
            "AAPL": 150.12,
            "AMZN": 3173.18,
            "GOOGL": 2742.39,
            "MSFT": 296.71,
            "TSLA": 1007.08,
        }
        return round(mock_prices.get(stock, 0.0), 2)

    def get_cashback_analysis(self, year: int, month: int) -> Dict[str, float]:
        """
        Анализ выгодности категорий повышенного кэшбэка.
        Возвращает JSON: {"Категория": сумма_кэшбэка}
        """
        try:
            df = self.read_excel_data()
            result = self.transaction_services.calculate_cashback_by_category(df, year, month)
            return result

        except Exception as e:
            print(f"Ошибка при анализе кэшбэка: {e}")
            return {}

    def get_cashback_analysis_with_details(self, year: int, month: int) -> Dict[str, Any]:
        """
        Расширенный анализ кешбэка с деталями
        """
        try:
            df = self.read_excel_data()
            analysis = self.transaction_services.analyze_transaction_patterns(df, year, month)

            # Добавляем базовый анализ кешбэка
            cashback_analysis = self.transaction_services.calculate_cashback_by_category(df, year, month)
            top_categories = self.transaction_services.get_top_cashback_categories(df, year, month, 5)

            return {
                'month': f"{year}-{month:02d}",
                'cashback_by_category': cashback_analysis,
                'top_cashback_categories': top_categories,
                'transaction_patterns': analysis
            }

        except Exception as e:
            print(f"Ошибка при расширенном анализе: {e}")
            return {}


def get_main_data(datetime_str: str) -> Dict:
    """
    Главная функция для получения всех данных
    Args:
        datetime_str: строка с датой и временем в формате "YYYY-MM-DD HH:MM:SS"
    Returns:
        dict: JSON структура с данными
    """
    from .utils import parse_datetime, get_greeting_by_time

    try:
        target_date = parse_datetime(datetime_str)
        print(f"Целевая дата: {target_date.strftime('%d.%m.%Y %H:%M')}")

        service = DataService()
        df = service.read_excel_data()

        # Проверяем, что целевая дата в пределах данных
        if 'Дата операции' in df.columns and not df.empty:
            min_date = df['Дата операции'].min()
            max_date = df['Дата операции'].max()

            if target_date.year != 2021:
                print(f"⚠️ Внимание: данные только за 2021 год!")
                print(f"   Использую ближайшую доступную дату: {max_date}")
                target_date = max_date
            elif target_date < min_date:
                print(f"⚠️ Внимание: целевая дата раньше данных!")
                print(f"   Использую первую доступную дату: {min_date}")
                target_date = min_date
            elif target_date > max_date:
                print(f"⚠️ Внимание: целевая дата позже данных!")
                print(f"   Использую последнюю доступную дату: {max_date}")
                target_date = max_date

        filtered_df = service.filter_data_by_month(df, target_date)
        print(f"Найдено транзакций за {target_date.strftime('%B %Y')}: {len(filtered_df)}")

        result = {
            "greeting": get_greeting_by_time(target_date),
            "cards": service.calculate_card_statistics(filtered_df),
            "top_transactions": service.get_top_transactions(filtered_df, 5),
            "currency_rates": service.get_currency_rates(),
            "stock_prices": service.get_stock_prices()
        }

        return result

    except Exception as e:
        print(f"Ошибка: {e}")
        return {
            "greeting": "Ошибка",
            "cards": [],
            "top_transactions": [],
            "currency_rates": [],
            "stock_prices": []
        }


# Функция для веб-интерфейса (если будет)
def get_data_for_web(target_date: datetime = None) -> Dict:
    """Альтернативная функция для веб-интерфейса"""
    if target_date is None:
        target_date = datetime.now()

    datetime_str = target_date.strftime("%Y-%m-%d %H:%M:%S")
    return get_main_data(datetime_str)


def get_cashback_analysis(year: int, month: int) -> Dict[str, Any]:
    """
    API функция для анализа кешбэка по категориям
    """
    try:
        service = DataService()

        # Базовый анализ
        cashback_data = service.get_cashback_analysis(year, month)

        # Расширенный анализ (опционально)
        detailed_analysis = service.get_cashback_analysis_with_details(year, month)

        return {
            "status": "success",
            "year": year,
            "month": month,
            "cashback_by_category": cashback_data,
            "detailed_analysis": detailed_analysis
        }

    except Exception as e:
        return {
            "status": "error",
            "message": str(e),
            "cashback_by_category": {}
        }

