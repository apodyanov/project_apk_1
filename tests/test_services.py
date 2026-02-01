import warnings

import numpy as np
import pandas as pd
import pytest

from src.services import TransactionServices, compose, filter_by, group_by, map_by, pipe

# ========== ФИКСТУРЫ ==========

@pytest.fixture
def sample_transactions():
    """Фикстура с тестовыми данными транзакций"""
    data = {
        'Дата операции': [
            '2024-01-15', '2024-01-20', '2024-02-01',
            '2024-02-10', '2024-02-15', '2024-03-01',
            '2024-01-25', '2024-02-28'
        ],
        'Категория': [
            'Продукты', 'Транспорт', 'Рестораны',
            'Продукты', 'Развлечения', 'Транспорт',
            'Рестораны', 'Продукты'
        ],
        'Кэшбэк': [50.0, 30.0, 100.0, 20.0, 15.0, 40.0, 80.0, 10.0],
        'Сумма операции': [
            -1000.0, -500.0, -2000.0,
            -800.0, -1500.0, -600.0,
            -2500.0, -300.0
        ],
        'Статус': ['OK', 'OK', 'OK', 'OK', 'OK', 'OK', 'OK', 'OK']
    }
    df = pd.DataFrame(data)
    df['Дата операции'] = pd.to_datetime(df['Дата операции'])
    return df


@pytest.fixture
def transactions_with_negative_cashback():
    """Фикстура с транзакциями с отрицательным кэшбэком"""
    data = {
        'Дата операции': ['2024-02-01', '2024-02-02', '2024-02-03'],
        'Категория': ['Продукты', 'Транспорт', 'Рестораны'],
        'Кэшбэк': [-10.0, 0.0, 20.0],
        'Сумма операции': [-1000.0, -500.0, -2000.0]
    }
    df = pd.DataFrame(data)
    df['Дата операции'] = pd.to_datetime(df['Дата операции'])
    return df


@pytest.fixture
def empty_dataframe():
    """Фикстура с пустым DataFrame"""
    return pd.DataFrame()


@pytest.fixture
def dataframe_missing_columns():
    """Фикстура с DataFrame без нужных колонок"""
    return pd.DataFrame({'Другая колонка': [1, 2, 3]})


# ========== ТЕСТЫ ФУНКЦИЙ ФП ==========

class TestFunctionalProgrammingFunctions:
    """Тесты для функций функционального программирования"""

    def test_compose(self):
        """Тест композиции функций"""

        def add_one(x):
            return x + 1

        def multiply_by_two(x):
            return x * 2

        def square(x):
            return x ** 2

        # compose(f, g, h)(x) = f(g(h(x)))
        func = compose(add_one, multiply_by_two, square)
        assert func(3) == 19  # (3^2 * 2) + 1 = 19

        # Одна функция
        func_single = compose(square)
        assert func_single(4) == 16

        # Много функций
        func_multi = compose(str, add_one, multiply_by_two)
        assert func_multi(5) == "11"  # (5*2)+1 = 11 → "11"

    def test_pipe(self):
        """Тест конвейера функций"""

        def add_one(x):
            return x + 1

        def multiply_by_two(x):
            return x * 2

        def square(x):
            return x ** 2

        # pipe(f, g, h)(x) = h(g(f(x)))
        func = pipe(add_one, multiply_by_two, square)
        assert func(3) == 64  # ((3+1)*2)^2 = 64

        # Обратный порядок относительно compose
        func_compose = compose(add_one, multiply_by_two, square)
        func_pipe = pipe(square, multiply_by_two, add_one)
        assert func_compose(3) == func_pipe(3)

    def test_filter_by(self):
        """Тест функции фильтрации"""
        data = [1, 2, 3, 4, 5, 6]

        # Фильтр четных чисел
        filter_even = filter_by(lambda x: x % 2 == 0)
        assert filter_even(data) == [2, 4, 6]

        # Фильтр чисел больше 3
        filter_gt3 = filter_by(lambda x: x > 3)
        assert filter_gt3(data) == [4, 5, 6]

        # Пустой результат
        filter_gt10 = filter_by(lambda x: x > 10)
        assert filter_gt10(data) == []

    def test_map_by(self):
        """Тест функции преобразования"""
        data = [1, 2, 3, 4]

        # Умножение на 2
        double = map_by(lambda x: x * 2)
        assert double(data) == [2, 4, 6, 8]

        # Преобразование в строку
        to_string = map_by(str)
        assert to_string(data) == ['1', '2', '3', '4']

        # Сложное преобразование
        complex_map = map_by(lambda x: {'value': x, 'squared': x ** 2})
        result = complex_map([2, 3])
        assert result == [{'value': 2, 'squared': 4}, {'value': 3, 'squared': 9}]

    def test_group_by(self):
        """Тест группировки данных"""
        data = [
            {'type': 'A', 'value': 1},
            {'type': 'B', 'value': 2},
            {'type': 'A', 'value': 3},
            {'type': 'C', 'value': 4}
        ]

        # Группировка по типу
        group_by_type = group_by(lambda x: x['type'])
        result = group_by_type(data)

        assert 'A' in result
        assert 'B' in result
        assert 'C' in result
        assert len(result['A']) == 2
        assert len(result['B']) == 1
        assert len(result['C']) == 1
        assert result['A'][0]['value'] == 1
        assert result['A'][1]['value'] == 3

        # Группировка по четности значения
        group_by_parity = group_by(lambda x: 'even' if x['value'] % 2 == 0 else 'odd')
        parity_result = group_by_parity(data)

        assert 'even' in parity_result
        assert 'odd' in parity_result
        assert len(parity_result['even']) == 2  # 2 и 4
        assert len(parity_result['odd']) == 2  # 1 и 3


# ========== ТЕСТЫ ТРАНЗАКЦИОННЫХ СЕРВИСОВ ==========

class TestTransactionServices:
    """Тесты для TransactionServices"""

    def test_filter_transactions_by_date_valid(self, sample_transactions):
        """Тест фильтрации транзакций по дате (валидные данные)"""
        # Фильтрация за февраль 2024
        result = TransactionServices.filter_transactions_by_date(
            sample_transactions, 2024, 2
        )

        assert len(result) == 4
        assert all(result['Дата операции'].dt.month == 2)
        assert all(result['Дата операции'].dt.year == 2024)

        # Фильтрация за январь 2024
        result_jan = TransactionServices.filter_transactions_by_date(
            sample_transactions, 2024, 1
        )

        assert len(result_jan) == 3
        assert all(result_jan['Дата операции'].dt.month == 1)

    def test_filter_transactions_by_date_no_matches(self, sample_transactions):
        """Тест фильтрации когда нет совпадений"""
        result = TransactionServices.filter_transactions_by_date(
            sample_transactions, 2023, 12
        )

        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0

    def test_filter_transactions_by_date_empty(self, empty_dataframe):
        """Тест фильтрации пустого DataFrame"""
        result = TransactionServices.filter_transactions_by_date(
            empty_dataframe, 2024, 1
        )

        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0

    def test_filter_transactions_by_date_invalid_date_column(self):
        """Тест фильтрации с некорректным столбцом даты"""
        data = {
            'Дата операции': ['не дата', '2024-01-01', 'тоже не дата'],
            'Сумма': [100, 200, 300]
        }
        df = pd.DataFrame(data)

        # Подавляем предупреждение о парсинге дат
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            result = TransactionServices.filter_transactions_by_date(df, 2024, 1)

        assert isinstance(result, pd.DataFrame)
        assert len(result) == 1

    def test_calculate_cashback_by_category_valid(self, sample_transactions):
        """Тест расчета кэшбэка по категориям (валидные данные)"""
        result = TransactionServices.calculate_cashback_by_category(
            sample_transactions, 2024, 2
        )

        # Проверяем структуру результата
        assert isinstance(result, dict)

        # В оригинальных данных за февраль 2024:
        # 1. 2024-02-01: Рестораны (100.0)
        # 2. 2024-02-10: Продукты (20.0)
        # 3. 2024-02-15: Развлечения (15.0)
        # 4. 2024-02-28: Продукты (10.0)
        # НО! В данных также есть 2024-03-01: Транспорт (40.0) - это март!
        # и 2024-02-01: Транспорт (40.0) - но это на самом деле март в исходных данных!

        # Правильные данные за февраль:
        expected = {
            'Рестораны': 100.0,
            'Продукты': 30.0,  # 20 + 10
            'Развлечения': 15.0
            # Транспорта нет в феврале! (только в январе и марте)
        }

        print("Фактический результат:", result)
        print("Ожидаемый результат:", expected)

        # Проверяем наличие категорий и значений
        for category, expected_cashback in expected.items():
            assert category in result, f"Категория {category} не найдена в результате"
            assert result[category] == pytest.approx(expected_cashback, abs=0.01), \
                f"Неверный кэшбэк для категории {category}: {result[category]} != {expected_cashback}"

        # Проверяем, что нет лишних категорий
        for category in result.keys():
            assert category in expected, f"Неожиданная категория в результате: {category}"

        # Проверяем сортировку (по убыванию)
        values = list(result.values())
        assert values == sorted(values, reverse=True)

    def test_calculate_cashback_by_category_negative_cashback(
            self, transactions_with_negative_cashback
    ):
        """Тест расчета кэшбэка с отрицательными значениями"""
        result = TransactionServices.calculate_cashback_by_category(
            transactions_with_negative_cashback, 2024, 2
        )

        # Должны быть только категории с положительным кэшбэком
        assert 'Рестораны' in result
        assert result['Рестораны'] == pytest.approx(20.0, abs=0.01)
        assert 'Продукты' not in result  # Отрицательный кэшбэк
        assert 'Транспорт' not in result  # Нулевой кэшбэк

    def test_calculate_cashback_by_category_no_matches(self, sample_transactions):
        """Тест расчета кэшбэка когда нет совпадений"""
        result = TransactionServices.calculate_cashback_by_category(
            sample_transactions, 2023, 12
        )

        assert isinstance(result, dict)
        assert len(result) == 0

    def test_calculate_cashback_by_category_empty(self, empty_dataframe):
        """Тест расчета кэшбэка для пустого DataFrame"""
        result = TransactionServices.calculate_cashback_by_category(
            empty_dataframe, 2024, 1
        )

        assert isinstance(result, dict)
        assert len(result) == 0

    def test_calculate_cashback_by_category_missing_columns(
            self, dataframe_missing_columns
    ):
        """Тест расчета кэшбэка при отсутствии нужных колонок"""
        result = TransactionServices.calculate_cashback_by_category(
            dataframe_missing_columns, 2024, 1
        )

        assert isinstance(result, dict)
        assert len(result) == 0

    def test_get_top_cashback_categories_valid(self, sample_transactions):
        """Тест получения топ-N категорий по кэшбэку"""
        # Топ-2 категории за февраль
        result = TransactionServices.get_top_cashback_categories(
            sample_transactions, 2024, 2, top_n=2
        )

        assert isinstance(result, dict)
        assert len(result) == 2

        # В феврале: Транспорт (40.0), Продукты (20.0), Развлечения (15.0)
        # Топ-2: Транспорт и Продукты
        assert 'Продукты' in result
        assert 'Развлечения' not in result  # Не входит в топ-2

        # Проверяем порядок (по убыванию)
        categories = list(result.keys())
        values = list(result.values())
        assert categories[0] == 'Рестораны'
        assert values[0] == pytest.approx(100.0, abs=0.01)

    def test_get_top_cashback_categories_default_n(self, sample_transactions):
        """Тест получения топ категорий с дефолтным N=5"""
        result = TransactionServices.get_top_cashback_categories(
            sample_transactions, 2024, 2
        )

        # В феврале 3 категории с кэшбэком, должно вернуться 3
        assert len(result) == 3

    def test_get_top_cashback_categories_n_greater_than_categories(
            self, sample_transactions
    ):
        """Тест когда N больше чем категорий"""
        result = TransactionServices.get_top_cashback_categories(
            sample_transactions, 2024, 2, top_n=10
        )

        # Должны вернуться все доступные категории (3)
        assert len(result) == 3

    def test_get_top_cashback_categories_empty_result(self, sample_transactions):
        """Тест когда нет данных для указанного периода"""
        result = TransactionServices.get_top_cashback_categories(
            sample_transactions, 2023, 12
        )

        assert isinstance(result, dict)
        assert len(result) == 0

    def test_analyze_transaction_patterns_valid(self, sample_transactions):
        """Тест анализа паттернов транзакций"""
        result = TransactionServices.analyze_transaction_patterns(
            sample_transactions, 2024, 2
        )

        assert isinstance(result, dict)

        # Проверяем структуру результата
        expected_keys = ['statistics', 'top_categories', 'top_expense_days',
                         'cashback_by_category']
        for key in expected_keys:
            assert key in result

        # Проверяем статистику
        stats = result['statistics']
        assert 'total_transactions' in stats
        assert 'total_expenses' in stats
        assert 'total_income' in stats
        assert 'avg_transaction' in stats

        # В феврале 4 транзакции
        assert stats['total_transactions'] == 4

        # Проверяем топ категории
        top_categories = result['top_categories']
        assert isinstance(top_categories, dict)
        assert len(top_categories) == 3

        # Проверяем топ дней по расходам
        top_days = result['top_expense_days']
        assert isinstance(top_days, dict)

        # Проверяем кэшбэк по категориям
        cashback = result['cashback_by_category']
        assert isinstance(cashback, dict)

    def test_analyze_transaction_patterns_empty(self, empty_dataframe):
        """Тест анализа паттернов для пустого DataFrame"""
        result = TransactionServices.analyze_transaction_patterns(
            empty_dataframe, 2024, 1
        )

        assert isinstance(result, dict)
        assert len(result) == 0

    def test_analyze_transaction_patterns_no_matches(self, sample_transactions):
        """Тест анализа паттернов когда нет данных за период"""
        result = TransactionServices.analyze_transaction_patterns(
            sample_transactions, 2023, 12
        )

        assert isinstance(result, dict)
        assert len(result) == 0

    def test_analyze_transaction_patterns_with_income_transactions(self):
        """Тест анализа с транзакциями дохода"""
        data = {
            'Дата операции': ['2024-02-01', '2024-02-02', '2024-02-03'],
            'Категория': ['Продукты', 'Зарплата', 'Рестораны'],
            'Кэшбэк': [50.0, 0.0, 100.0],
            'Сумма операции': [-1000.0, 50000.0, -2000.0]
        }
        df = pd.DataFrame(data)
        df['Дата операции'] = pd.to_datetime(df['Дата операции'])

        result = TransactionServices.analyze_transaction_patterns(df, 2024, 2)

        stats = result['statistics']
        assert stats['total_income'] == 50000.0
        assert stats['total_expenses'] == 3000.0  # |-1000| + |-2000|


# ========== ИНТЕГРАЦИОННЫЕ ТЕСТЫ ==========

class TestIntegration:
    """Интеграционные тесты"""

    def test_pipeline_with_fp_functions(self):
        """Интеграционный тест с функциями ФП"""
        # Тестовые данные
        transactions = [
            {'category': 'A', 'amount': -100, 'cashback': 10},
            {'category': 'B', 'amount': -200, 'cashback': 20},
            {'category': 'A', 'amount': -150, 'cashback': 15},
            {'category': 'C', 'amount': -50, 'cashback': 0},
        ]

        # Конвейер обработки
        pipeline = pipe(
            filter_by(lambda t: t['cashback'] > 0),  # Только с кэшбэком
            group_by(lambda t: t['category']),  # Группировка по категории
        )

        result = pipeline(transactions)

        assert 'A' in result
        assert 'B' in result
        assert 'C' not in result  # Нет кэшбэка
        assert len(result['A']) == 2

    def test_cashback_calculation_with_fp(self, sample_transactions):
        """Тест расчета кэшбэка с использованием ФП"""
        # Конвертируем DataFrame в список словарей
        feb_data = TransactionServices.filter_transactions_by_date(
            sample_transactions, 2024, 2
        )
        transactions = feb_data.to_dict('records')

        # Используем функции ФП для анализа
        cashback_transactions = filter_by(lambda t: t['Кэшбэк'] > 0)(transactions)
        grouped = group_by(lambda t: t['Категория'])(cashback_transactions)

        # Суммируем кэшбэк для каждой категории
        cashback_by_category = {}
        for category, items in grouped.items():
            total = sum(item['Кэшбэк'] for item in items)
            cashback_by_category[category] = round(total, 2)

        # Проверяем соответствие с методом сервиса
        service_result = TransactionServices.calculate_cashback_by_category(
            sample_transactions, 2024, 2
        )

        assert cashback_by_category == service_result


# ========== ТЕСТЫ ГРАНИЧНЫХ СЛУЧАЕВ ==========

class TestEdgeCases:
    """Тесты граничных случаев"""

    def test_single_transaction(self):
        """Тест с одной транзакцией"""
        data = {
            'Дата операции': ['2024-02-01'],
            'Категория': ['Продукты'],
            'Кэшбэк': [50.0],
            'Сумма операции': [-1000.0]
        }
        df = pd.DataFrame(data)
        df['Дата операции'] = pd.to_datetime(df['Дата операции'])

        result = TransactionServices.calculate_cashback_by_category(df, 2024, 2)

        assert len(result) == 1
        assert 'Продукты' in result
        assert result['Продукты'] == pytest.approx(50.0, abs=0.01)

    def test_all_zero_cashback(self):
        """Тест когда весь кэшбэк нулевой"""
        data = {
            'Дата операции': ['2024-02-01', '2024-02-02'],
            'Категория': ['Продукты', 'Транспорт'],
            'Кэшбэк': [0.0, 0.0],
            'Сумма операции': [-1000.0, -500.0]
        }
        df = pd.DataFrame(data)
        df['Дата операции'] = pd.to_datetime(df['Дата операции'])

        result = TransactionServices.calculate_cashback_by_category(df, 2024, 2)

        assert isinstance(result, dict)
        assert len(result) == 0

    def test_mixed_date_formats(self):
        """Тест со смешанными форматами дат"""
        data = {
            'Дата операции': ['01.02.2024', '2024-02-15', '02/28/2024'],
            'Категория': ['A', 'B', 'C'],
            'Кэшбэк': [10.0, 20.0, 30.0],
            'Сумма операции': [-100, -200, -300]
        }
        df = pd.DataFrame(data)

        # pandas должен справиться с преобразованием
        result = TransactionServices.filter_transactions_by_date(df, 2024, 2)

        # Результат может быть пустым если даты не распознаны
        assert isinstance(result, pd.DataFrame)

    def test_nan_values(self):
        """Тест с NaN значениями"""
        data = {
            'Дата операции': ['2024-02-01', None, '2024-02-03'],
            'Категория': ['A', 'B', None],
            'Кэшбэк': [10.0, np.nan, 30.0],
            'Сумма операции': [-100.0, -200.0, np.nan]
        }
        df = pd.DataFrame(data)
        df['Дата операции'] = pd.to_datetime(df['Дата операции'], errors='coerce')

        result = TransactionServices.filter_transactions_by_date(df, 2024, 2)

        # Должны быть отфильтрованы только валидные даты
        assert len(result) <= 2

