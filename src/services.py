import pandas as pd
from datetime import datetime
import requests
from typing import List, Dict
import os
from dotenv import load_dotenv

from src.utils import load_user_settings, format_date_for_display

load_dotenv()


class DataService:
    def __init__(self):
        self.excel_path = "data/operations.xlsx"
        self.settings = load_user_settings()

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
