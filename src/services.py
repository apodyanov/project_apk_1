from functools import reduce
from operator import itemgetter
from typing import Dict, Any, Callable

import pandas as pd


# ========== ФУНКЦИИ ФУНКЦИОНАЛЬНОГО ПРОГРАММИРОВАНИЯ ==========

def compose(*functions: Callable) -> Callable:
    """Композиция функций: compose(f, g)(x) = f(g(x))"""

    def composed(arg):
        result = arg
        for func in reversed(functions):
            result = func(result)
        return result

    return composed


def pipe(*functions: Callable) -> Callable:
    """Конвейер функций: pipe(f, g)(x) = g(f(x))"""

    def piped(arg):
        result = arg
        for func in functions:
            result = func(result)
        return result

    return piped


def filter_by(predicate: Callable) -> Callable:
    """Возвращает функцию для фильтрации по предикату"""
    return lambda data: [item for item in data if predicate(item)]


def map_by(func: Callable) -> Callable:
    """Возвращает функцию для преобразования каждого элемента"""
    return lambda data: [func(item) for item in data]


def group_by(key_func: Callable) -> Callable:
    """Группирует данные по ключу"""
    return lambda data: reduce(
        lambda acc, item: {
            **acc,
            key_func(item): [*acc.get(key_func(item), []), item]
        },
        data,
        {}
    )


# ========== СЕРВИСЫ ==========

class TransactionServices:
    """Сервисы для работы с транзакциями"""

    @staticmethod
    def filter_transactions_by_date(data: pd.DataFrame, year: int, month: int) -> pd.DataFrame:
        """
        Фильтрует транзакции по году и месяцу.
        Использует функциональный подход
        """
        if data.empty or 'Дата операции' not in data.columns:
            return pd.DataFrame()

        try:
            # Убедимся, что дата в правильном формате
            if not pd.api.types.is_datetime64_any_dtype(data['Дата операции']):
                data['Дата операции'] = pd.to_datetime(data['Дата операции'], errors='coerce')

            # Фильтрация
            mask = (data['Дата операции'].dt.year == year) & (data['Дата операции'].dt.month == month)
            filtered = data[mask].copy()

            print(f"Фильтрация за {month}.{year}: найдено {len(filtered)} транзакций")
            return filtered

        except Exception as e:
            print(f"Ошибка фильтрации по дате: {e}")
            return pd.DataFrame()

    @staticmethod
    def calculate_cashback_by_category(data: pd.DataFrame, year: int, month: int) -> Dict[str, float]:
        """
        Анализирует выгодность категорий для повышенного кешбэка.
        Использует фактические значения кэшбэка из колонки 'Кэшбэк'
        """
        from typing import Tuple, List

        # Проверяем наличие необходимых колонок
        required_columns = ['Дата операции', 'Категория', 'Кэшбэк']
        missing_columns = [col for col in required_columns if col not in data.columns]

        if data.empty or missing_columns:
            return {}

        try:
            # Фильтруем транзакции по дате
            mask = (data['Дата операции'].dt.year == year) & (data['Дата операции'].dt.month == month)
            filtered_data = data[mask].copy()

            if filtered_data.empty:
                return {}

            # Фильтруем только операции с положительным кэшбэком
            positive_cashback = filtered_data[filtered_data['Кэшбэк'] > 0]

            if positive_cashback.empty:
                return {}

            # Группируем по категориям и суммируем кэшбэк
            cashback_by_category = {}

            for category in positive_cashback['Категория'].unique():
                category_data = positive_cashback[positive_cashback['Категория'] == category]
                total_cashback = category_data['Кэшбэк'].sum()
                cashback_by_category[str(category)] = round(float(total_cashback), 2)

            # Сортируем по убыванию кэшбэка
            sorted_items: List[Tuple[str, float]] = sorted(
                cashback_by_category.items(),
                key=lambda x: x[1],
                reverse=True
            )

            return dict(sorted_items)

        except Exception:
            return {}

    @staticmethod
    def get_top_cashback_categories(data: pd.DataFrame, year: int, month: int, top_n: int = 5) -> Dict[str, float]:
        """
        Возвращает топ-N категорий по кешбэку
        """
        from typing import List, Tuple

        cashback_by_category = TransactionServices.calculate_cashback_by_category(data, year, month)

        if not cashback_by_category:
            return {}

        # Преобразуем в список кортежей для сортировки
        items: List[Tuple[str, float]] = list(cashback_by_category.items())

        # Сортируем и берем первые top_n
        sorted_items = sorted(items, key=lambda x: x[1], reverse=True)
        top_items = sorted_items[:top_n]

        return dict(top_items)

    @staticmethod
    def analyze_transaction_patterns(data: pd.DataFrame, year: int, month: int) -> Dict[str, Any]:
        """
        Анализ паттернов транзакций за месяц
        """
        if data.empty:
            return {}

        filtered_data = TransactionServices.filter_transactions_by_date(data, year, month)

        if filtered_data.empty:
            return {}

        # Преобразуем в список словарей
        transactions = filtered_data.to_dict('records')

        # 1. Общая статистика
        def calculate_statistics(trans_list):
            total_expenses = sum(t['Сумма операции'] for t in trans_list if t['Сумма операции'] < 0)
            total_income = sum(t['Сумма операции'] for t in trans_list if t['Сумма операции'] > 0)
            avg_transaction = (total_expenses + total_income) / len(trans_list) if trans_list else 0

            return {
                'total_transactions': len(trans_list),
                'total_expenses': abs(total_expenses),
                'total_income': total_income,
                'avg_transaction': avg_transaction
            }

        # 2. Самые частые категории
        def get_top_categories(trans_list, n=3):
            categories = [t.get('Категория', 'Не указана') for t in trans_list]
            from collections import Counter
            return dict(Counter(categories).most_common(n))

        # 3. Дни с наибольшими расходами
        def get_top_expense_days(trans_list, n=3):
            expenses_by_day = {}
            for t in trans_list:
                if t['Сумма операции'] < 0:
                    date_key = t['Дата операции'].strftime('%Y-%m-%d')
                    expenses_by_day[date_key] = expenses_by_day.get(date_key, 0) + abs(t['Сумма операции'])

            sorted_days = sorted(expenses_by_day.items(), key=itemgetter(1), reverse=True)
            return dict(sorted_days[:n])

        # Композиция анализа
        analysis_pipeline = pipe(
            lambda x: {
                'statistics': calculate_statistics(x),
                'top_categories': get_top_categories(x, 3),
                'top_expense_days': get_top_expense_days(x, 3),
                'cashback_by_category': TransactionServices.calculate_cashback_by_category(filtered_data, year, month)
            }
        )

        return analysis_pipeline(transactions)
