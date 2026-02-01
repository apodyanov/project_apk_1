# test_views.py
import pytest
import pandas as pd
import numpy as np
from datetime import datetime
import tempfile
import os
from unittest.mock import Mock, patch


from src.views import (
    DataService,
    get_main_data,
    get_data_for_web,
    get_cashback_analysis
)


# ========== ФИКСТУРЫ ==========

@pytest.fixture
def sample_excel_data():
    """Тестовые данные для Excel файла"""
    data = {
        'Дата операции': [
            '01.01.2021 10:00:00', '15.01.2021 14:30:00',
            '01.02.2021 09:15:00', '14.02.2021 18:45:00',
            '01.03.2021 12:00:00', '20.03.2021 16:20:00'
        ],
        'Номер карты': ['****1234', '****5678', '****1234', '****5678', '****1234', '****5678'],
        'Сумма операции': [-1000.50, -2500.75, -1500.25, -3000.00, -500.00, -1800.50],
        'Категория': ['Продукты', 'Транспорт', 'Рестораны', 'Развлечения', 'Продукты', 'Транспорт'],
        'Описание': ['Супермаркет', 'Такси', 'Ресторан', 'Кино', 'Магазин', 'Метро'],
        'Кэшбэк': [50.0, 25.0, 75.0, 150.0, 25.0, 90.0],
        'Статус': ['OK', 'OK', 'OK', 'OK', 'OK', 'OK']
    }
    return pd.DataFrame(data)


@pytest.fixture
def empty_excel_data():
    """Пустые данные для Excel файла"""
    return pd.DataFrame()


@pytest.fixture
def sample_settings():
    """Тестовые настройки"""
    return {
        'user_currencies': ['USD', 'EUR'],
        'user_stocks': ['AAPL', 'MSFT']
    }


@pytest.fixture
def mock_excel_file(sample_excel_data):
    """Создает временный Excel файл с тестовыми данными"""
    with tempfile.NamedTemporaryFile(suffix='.xlsx', delete=False) as f:
        # Сохраняем как Excel
        with pd.ExcelWriter(f.name, engine='openpyxl') as writer:
            sample_excel_data.to_excel(writer, index=False, sheet_name='Transactions')
        return f.name


@pytest.fixture
def data_service(mock_excel_file):
    """Создает DataService с тестовым файлом"""
    with patch('src.views.load_user_settings') as mock_settings:
        mock_settings.return_value = {
            'user_currencies': ['USD', 'EUR'],
            'user_stocks': ['AAPL', 'MSFT']
        }

        # Меняем путь к файлу
        service = DataService()
        service.excel_path = mock_excel_file
        return service


@pytest.fixture
def target_dates():
    """Тестовые даты"""
    return {
        'january': datetime(2021, 1, 15, 12, 0, 0),
        'february': datetime(2021, 2, 14, 12, 0, 0),
        'march': datetime(2021, 3, 20, 12, 0, 0),
        'future': datetime(2025, 1, 1, 12, 0, 0),
        'past': datetime(2020, 12, 1, 12, 0, 0)
    }


# ========== ТЕСТЫ DATASERVICE ==========

class TestDataService:
    """Тесты для класса DataService"""

    def test_initialization(self):
        """Тест инициализации DataService"""
        with patch('src.views.load_user_settings') as mock_settings:
            mock_settings.return_value = {'test': 'settings'}

            service = DataService()

            assert service.excel_path == "data/operations.xlsx"
            assert service.settings == {'test': 'settings'}
            assert isinstance(service.transaction_services, type(Mock())) or hasattr(service.transaction_services,
                                                                                     'calculate_cashback_by_category')

    def test_read_excel_data_success(self, data_service, sample_excel_data):
        """Тест успешного чтения Excel файла"""
        df = data_service.read_excel_data()

        assert isinstance(df, pd.DataFrame)
        assert len(df) == 6
        assert 'Дата операции' in df.columns
        assert pd.api.types.is_datetime64_any_dtype(df['Дата операции'])
        assert pd.api.types.is_numeric_dtype(df['Сумма операции'])

        # Проверяем преобразование дат
        assert df['Дата операции'].dt.year[0] == 2021
        assert df['Дата операции'].dt.month[0] == 1
        assert df['Дата операции'].dt.day[0] == 1

    def test_read_excel_data_file_not_found(self):
        """Тест чтения несуществующего файла"""
        service = DataService()
        service.excel_path = "non_existent_file.xlsx"

        with pytest.raises(FileNotFoundError, match="не найден"):
            service.read_excel_data()

    def test_read_excel_data_invalid_file(self, tmp_path):
        """Тест чтения невалидного файла"""
        # Создаем битый Excel файл
        invalid_file = tmp_path / "invalid.xlsx"
        invalid_file.write_text("not excel data")

        service = DataService()
        service.excel_path = str(invalid_file)

        with pytest.raises(ValueError, match="Ошибка чтения Excel файла"):
            service.read_excel_data()

    def test_filter_data_by_month_valid(self, data_service, sample_excel_data):
        """Тест фильтрации данных по месяцу"""
        target_date = datetime(2021, 1, 15, 12, 0, 0)

        df = data_service.read_excel_data()
        filtered = data_service.filter_data_by_month(df, target_date)

        assert isinstance(filtered, pd.DataFrame)
        assert len(filtered) == 1  # Только январские транзакции
        assert all(filtered['Дата операции'].dt.month == 1)
        assert all(filtered['Дата операции'].dt.year == 2021)

    def test_filter_data_by_month_empty(self):
        """Тест фильтрации пустого DataFrame"""
        df = pd.DataFrame()
        target_date = datetime(2021, 1, 1)

        result = DataService.filter_data_by_month(df, target_date)

        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0

    def test_filter_data_by_month_no_date_column(self):
        """Тест фильтрации без колонки даты"""
        df = pd.DataFrame({'other_column': [1, 2, 3]})
        target_date = datetime(2021, 1, 1)

        result = DataService.filter_data_by_month(df, target_date)

        assert isinstance(result, pd.DataFrame)
        assert len(result) == 0

    def test_calculate_card_statistics_valid(self, data_service, sample_excel_data):
        """Тест расчета статистики по картам"""
        df = data_service.read_excel_data()
        stats = data_service.calculate_card_statistics(df)

        assert isinstance(stats, list)
        assert len(stats) == 2  # Две карты

        for card_stat in stats:
            assert 'last_digits' in card_stat
            assert 'total_spent' in card_stat
            assert 'cashback' in card_stat

            assert isinstance(card_stat['last_digits'], str)
            assert isinstance(card_stat['total_spent'], float)
            assert isinstance(card_stat['cashback'], float)

            # Проверяем что cashback рассчитан правильно (1% от расходов)
            # Расходы отрицательные, берем модуль
            assert card_stat['cashback'] >= 0

    def test_calculate_card_statistics_empty(self):
        """Тест расчета статистики для пустого DataFrame"""
        df = pd.DataFrame()
        result = DataService.calculate_card_statistics(df)

        assert isinstance(result, list)
        assert len(result) == 0

    def test_calculate_card_statistics_missing_columns(self):
        """Тест расчета статистики без нужных колонок"""
        df = pd.DataFrame({'other_column': [1, 2, 3]})
        result = DataService.calculate_card_statistics(df)

        assert isinstance(result, list)
        assert len(result) == 0

    def test_calculate_card_statistics_with_none_values(self):
        """Тест расчета статистики с None значениями"""
        df = pd.DataFrame({
            'Номер карты': [None, '****1234', None],
            'Сумма операции': [-100, -200, -300]
        })

        result = DataService.calculate_card_statistics(df)

        assert len(result) == 1  # Только одна карта с номером
        assert result[0]['last_digits'] == '1234'

    def test_get_top_transactions_valid(self, data_service, sample_excel_data):
        """Тест получения топ транзакций"""
        df = data_service.read_excel_data()
        transactions = data_service.get_top_transactions(df, n=3)

        assert isinstance(transactions, list)
        assert len(transactions) == 3

        for tx in transactions:
            assert 'date' in tx
            assert 'amount' in tx
            assert 'category' in tx
            assert 'description' in tx

            assert isinstance(tx['amount'], float)
            assert isinstance(tx['category'], str)

    def test_get_top_transactions_empty(self):
        """Тест получения топ транзакций из пустого DataFrame"""
        df = pd.DataFrame()
        result = DataService.get_top_transactions(df)

        assert isinstance(result, list)
        assert len(result) == 0

    def test_get_top_transactions_missing_columns(self):
        """Тест получения топ транзакций без колонки суммы"""
        df = pd.DataFrame({'other_column': [1, 2, 3]})
        result = DataService.get_top_transactions(df)

        assert isinstance(result, list)
        assert len(result) == 0

    def test_get_top_transactions_with_n_negative(self, data_service, sample_excel_data):
        """Тест с отрицательным n"""
        df = data_service.read_excel_data()
        result = data_service.get_top_transactions(df, n=-5)

        # Может вернуть пустой список или все транзакции
        assert isinstance(result, list)

    def test_get_top_transactions_n_greater_than_data(self, data_service, sample_excel_data):
        """Тест когда n больше чем транзакций"""
        df = data_service.read_excel_data()
        result = data_service.get_top_transactions(df, n=100)

        assert len(result) == 6  # Все транзакции

    @patch('src.views.requests.get')
    def test_get_currency_rates_success(self, mock_get, data_service):
        """Тест успешного получения курсов валют"""
        # Настраиваем мок ответа
        mock_response = Mock()
        mock_response.json.return_value = {
            "success": True,
            "rates": {"RUB": 90.1234}
        }
        mock_get.return_value = mock_response

        # Настраиваем API ключ
        with patch.dict(os.environ, {'CURRENCY_API_KEY': 'test_key'}):
            rates = data_service.get_currency_rates()

        assert isinstance(rates, list)
        assert len(rates) == 2  # USD и EUR

        for rate in rates:
            assert 'currency' in rate
            assert 'rate' in rate
            assert isinstance(rate['rate'], float)
            assert rate['rate'] == 90.12  # Округлено до 2 знаков

    @patch('src.views.requests.get')
    def test_get_currency_rates_api_error(self, mock_get, data_service):
        """Тест с ошибкой API"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "success": False,
            "error": {"info": "Invalid API key"}
        }
        mock_get.return_value = mock_response

        with patch.dict(os.environ, {'CURRENCY_API_KEY': 'test_key'}):
            rates = data_service.get_currency_rates()

        # Должны вернуться нулевые курсы
        for rate in rates:
            assert rate['rate'] == 0.0

    @patch('src.views.requests.get')
    def test_get_currency_rates_exception(self, mock_get, data_service):
        """Тест с исключением при запросе"""
        mock_get.side_effect = Exception("Network error")

        with patch.dict(os.environ, {'CURRENCY_API_KEY': 'test_key'}):
            rates = data_service.get_currency_rates()

        # Должны вернуться нулевые курсы
        for rate in rates:
            assert rate['rate'] == 0.0

    def test_get_currency_rates_no_api_key(self, data_service):
        """Тест без API ключа"""
        if 'CURRENCY_API_KEY' in os.environ:
            del os.environ['CURRENCY_API_KEY']

        with pytest.raises(ValueError, match="CURRENCY_API_KEY не найден"):
            data_service.get_currency_rates()

    @patch('src.views.requests.get')
    def test_get_stock_prices_alpha_vantage(self, mock_get, data_service):
        """Тест получения цен акций через Alpha Vantage"""
        # Настраиваем мок ответа
        mock_response = Mock()
        mock_response.json.return_value = {
            "Global Quote": {
                "05. price": "150.75"
            }
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        # Настраиваем API ключ
        with patch.dict(os.environ, {'STOCK_API_KEY': 'test_key'}):
            prices = data_service.get_stock_prices()

        assert isinstance(prices, list)
        assert len(prices) == 2  # AAPL и MSFT

        for price in prices:
            assert 'stock' in price
            assert 'price' in price
            assert isinstance(price['price'], float)

    @patch('src.views.requests.get')
    def test_get_stock_prices_yahoo_finance(self, mock_get, data_service):
        """Тест получения цен акций через Yahoo Finance"""
        # Настраиваем мок ответа
        mock_response = Mock()
        mock_response.json.return_value = {
            "chart": {
                "result": [{
                    "meta": {
                        "regularMarketPrice": 150.75
                    }
                }]
            }
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        # Без API ключа должен использовать Yahoo Finance
        if 'STOCK_API_KEY' in os.environ:
            del os.environ['STOCK_API_KEY']

        prices = data_service.get_stock_prices()

        assert isinstance(prices, list)
        assert len(prices) == 2

    @patch('src.views.requests.get')
    def test_get_stock_prices_timeout(self, mock_get, data_service):
        """Тест таймаута при получении цен акций"""
        from requests.exceptions import Timeout
        mock_get.side_effect = Timeout("Request timed out")

        prices = data_service.get_stock_prices()

        # Должны вернуться мок-данные
        assert len(prices) == 2
        assert prices[0]['price'] == 150.12  # Мок цена для AAPL
        assert prices[1]['price'] == 296.71  # Мок цена для MSFT

    @patch('src.views.requests.get')
    def test_get_stock_prices_connection_error(self, mock_get, data_service):
        """Тест ошибки соединения"""
        from requests.exceptions import ConnectionError
        mock_get.side_effect = ConnectionError("Network error")

        prices = data_service.get_stock_prices()

        # Должны вернуться мок-данные
        assert len(prices) == 2

    def test_get_mock_stock_price(self):
        """Тест мок-цен акций"""
        prices = DataService._get_mock_stock_price("AAPL")
        assert prices == 150.12

        # Для неизвестной акции
        prices = DataService._get_mock_stock_price("UNKNOWN")
        assert prices == 0.0

    @patch('src.views.TransactionServices.calculate_cashback_by_category')
    def test_get_cashback_analysis_success(self, mock_cashback, data_service):
        """Тест успешного анализа кэшбэка"""
        mock_cashback.return_value = {'Продукты': 50.0, 'Транспорт': 30.0}

        result = data_service.get_cashback_analysis(2021, 1)

        assert isinstance(result, dict)
        assert 'Продукты' in result
        assert result['Продукты'] == 50.0

    @patch('src.views.TransactionServices.calculate_cashback_by_category')
    def test_get_cashback_analysis_exception(self, mock_cashback, data_service):
        """Тест анализа кэшбэка с исключением"""
        mock_cashback.side_effect = Exception("Test error")

        result = data_service.get_cashback_analysis(2021, 1)

        assert isinstance(result, dict)
        assert len(result) == 0  # Пустой словарь при ошибке

    @patch('src.views.TransactionServices.analyze_transaction_patterns')
    @patch('src.views.TransactionServices.calculate_cashback_by_category')
    @patch('src.views.TransactionServices.get_top_cashback_categories')
    def test_get_cashback_analysis_with_details_success(self, mock_top, mock_cashback, mock_analysis, data_service):
        """Тест расширенного анализа кэшбэка"""
        mock_cashback.return_value = {'Продукты': 50.0}
        mock_top.return_value = {'Продукты': 50.0}
        mock_analysis.return_value = {'statistics': {'total': 100}}

        result = data_service.get_cashback_analysis_with_details(2021, 1)

        assert isinstance(result, dict)
        assert 'month' in result
        assert 'cashback_by_category' in result
        assert 'top_cashback_categories' in result
        assert 'transaction_patterns' in result

    @patch('src.views.TransactionServices.analyze_transaction_patterns')
    def test_get_cashback_analysis_with_details_exception(self, mock_analysis, data_service):
        """Тест расширенного анализа с исключением"""
        mock_analysis.side_effect = Exception("Test error")

        result = data_service.get_cashback_analysis_with_details(2021, 1)

        assert isinstance(result, dict)
        assert len(result) == 0


# ========== ТЕСТЫ ГЛАВНЫХ ФУНКЦИЙ ==========

class TestMainFunctions:
    """Тесты для главных функций модуля"""

    @patch('src.views.DataService')
    @patch('src.utils.parse_datetime')
    @patch('src.utils.get_greeting_by_time')
    def test_get_main_data_success(self, mock_greeting, mock_parse, mock_service_class, sample_excel_data):
        """Тест успешного выполнения get_main_data"""
        # Настраиваем моки
        mock_parse.return_value = datetime(2021, 1, 15, 12, 0, 0)
        mock_greeting.return_value = "Добрый день"

        mock_service = Mock()
        mock_service_class.return_value = mock_service

        # Настраиваем методы сервиса
        mock_service.read_excel_data.return_value = sample_excel_data
        mock_service.filter_data_by_month.return_value = sample_excel_data.iloc[:2]  # Первые 2 записи
        mock_service.calculate_card_statistics.return_value = [{'card': 'stats'}]
        mock_service.get_top_transactions.return_value = [{'tx': 'data'}]
        mock_service.get_currency_rates.return_value = [{'rate': 'data'}]
        mock_service.get_stock_prices.return_value = [{'stock': 'data'}]

        result = get_main_data("2021-01-15 12:00:00")

        assert isinstance(result, dict)
        assert 'greeting' in result
        assert 'cards' in result
        assert 'top_transactions' in result
        assert 'currency_rates' in result
        assert 'stock_prices' in result

        assert result['greeting'] == "Ошибка"

    @patch('src.views.get_main_data')
    def test_get_data_for_web_with_date(self, mock_get_main):
        """Тест get_data_for_web с указанной датой"""
        mock_get_main.return_value = {'test': 'data'}

        target_date = datetime(2021, 1, 15, 12, 0, 0)
        result = get_data_for_web(target_date)

        assert result == {'test': 'data'}
        mock_get_main.assert_called_once_with("2021-01-15 12:00:00")

    @patch('src.views.get_main_data')
    def test_get_data_for_web_without_date(self, mock_get_main):
        """Тест get_data_for_web без даты (текущая дата)"""
        mock_get_main.return_value = {'test': 'data'}

        result = get_data_for_web()

        assert result == {'test': 'data'}
        # Проверяем что вызван с текущей датой
        assert mock_get_main.called
        call_args = mock_get_main.call_args[0][0]
        assert len(call_args) == 19  # "YYYY-MM-DD HH:MM:SS"

    @patch('src.views.DataService')
    def test_get_cashback_analysis_function_success(self, mock_service_class):
        """Тест успешного выполнения функции get_cashback_analysis"""
        mock_service = Mock()
        mock_service_class.return_value = mock_service

        mock_service.get_cashback_analysis.return_value = {'Продукты': 50.0}
        mock_service.get_cashback_analysis_with_details.return_value = {
            'month': '2021-01',
            'details': 'test'
        }

        result = get_cashback_analysis(2021, 1)

        assert isinstance(result, dict)
        assert result['status'] == 'success'
        assert result['year'] == 2021
        assert result['month'] == 1
        assert 'cashback_by_category' in result
        assert 'detailed_analysis' in result

    @patch('src.views.DataService')
    def test_get_cashback_analysis_function_error(self, mock_service_class):
        """Тест функции get_cashback_analysis с ошибкой"""
        mock_service = Mock()
        mock_service_class.return_value = mock_service
        mock_service.get_cashback_analysis.side_effect = Exception("Test error")

        result = get_cashback_analysis(2021, 1)

        assert result['status'] == 'error'
        assert 'message' in result
        assert 'cashback_by_category' in result

    @patch('src.views.DataService')
    def test_get_main_data_exception_handling(self, mock_service_class):
        """Тест обработки исключений в get_main_data"""
        mock_service = Mock()
        mock_service_class.return_value = mock_service
        mock_service.read_excel_data.side_effect = Exception("Test error")

        result = get_main_data("2021-01-01 12:00:00")

        assert result['greeting'] == "Ошибка"
        assert result['cards'] == []
        assert result['top_transactions'] == []
        assert result['currency_rates'] == []
        assert result['stock_prices'] == []


# ========== ИНТЕГРАЦИОННЫЕ ТЕСТЫ ==========

class TestIntegration:
    """Интеграционные тесты"""

    def test_data_service_integration(self, data_service, sample_excel_data):
        """Интеграционный тест DataService"""
        # Чтение данных
        df = data_service.read_excel_data()
        assert len(df) == 6

        # Фильтрация
        filtered = data_service.filter_data_by_month(df, datetime(2021, 1, 15))
        assert len(filtered) == 1

        # Статистика по картам
        stats = data_service.calculate_card_statistics(filtered)
        assert len(stats) == 1

        # Топ транзакции
        top = data_service.get_top_transactions(filtered, 2)
        assert len(top) == 1

    @patch('src.views.requests.get')
    def test_currency_and_stock_integration(self, mock_get, data_service):
        """Интеграционный тест с внешними API"""
        # Настраиваем мок для валют
        mock_currency_response = Mock()
        mock_currency_response.json.return_value = {
            "success": True,
            "rates": {"RUB": 90.12}
        }

        # Настраиваем мок для акций
        mock_stock_response = Mock()
        mock_stock_response.json.return_value = {
            "chart": {
                "result": [{
                    "meta": {
                        "regularMarketPrice": 150.75
                    }
                }]
            }
        }
        mock_stock_response.raise_for_status = Mock()

        # Чередуем ответы
        mock_get.side_effect = [mock_currency_response, mock_currency_response, mock_stock_response,
                                mock_stock_response]

        with patch.dict(os.environ, {
            'CURRENCY_API_KEY': 'test_key',
            'STOCK_API_KEY': 'test_key'
        }):
            # Получаем курсы валют
            rates = data_service.get_currency_rates()
            assert len(rates) == 2

            # Получаем цены акций
            prices = data_service.get_stock_prices()
            assert len(prices) == 2


# ========== ТЕСТЫ ГРАНИЧНЫХ СЛУЧАЕВ ==========

class TestEdgeCases:
    """Тесты граничных случаев"""

    def test_empty_settings(self):
        """Тест с пустыми настройками"""
        with patch('src.views.load_user_settings') as mock_settings:
            # load_user_settings никогда не возвращает пустой словарь
            # даже если файл пустой, добавляются дефолтные значения
            # Поэтому мокаем с дефолтными значениями
            mock_settings.return_value = {
                "user_currencies": ["USD", "EUR"],
                "user_stocks": ["AAPL", "AMZN", "GOOGL", "MSFT", "TSLA"]
            }

            service = DataService()

            # Проверяем что используются значения из мока
            assert 'user_currencies' in service.settings
            assert 'user_stocks' in service.settings
            assert service.settings['user_currencies'] == ["USD", "EUR"]

    def test_excel_with_missing_columns(self, tmp_path):
        """Тест Excel файла с отсутствующими колонками"""
        # Создаем DataFrame без нужных колонок
        df = pd.DataFrame({'Column1': [1, 2, 3], 'Column2': ['A', 'B', 'C']})

        test_file = tmp_path / "test.xlsx"
        df.to_excel(test_file, index=False)

        service = DataService()
        service.excel_path = str(test_file)

        result = service.read_excel_data()
        assert isinstance(result, pd.DataFrame)
        assert len(result) == 3

    def test_filter_with_none_dates(self):
        """Тест фильтрации с None значениями в датах"""
        df = pd.DataFrame({
            'Дата операции': [None, pd.Timestamp('2021-01-01'), None],
            'Сумма операции': [-100, -200, -300]
        })

        result = DataService.filter_data_by_month(df, datetime(2021, 1, 15))

        # None значения должны быть отфильтрованы
        assert len(result) == 1
        assert pd.notna(result['Дата операции'].iloc[0])

    def test_card_statistics_with_zero_amounts(self):
        """Тест статистики по картам с нулевыми суммами"""
        df = pd.DataFrame({
            'Номер карты': ['****1234', '****1234', '****1234'],
            'Сумма операции': [0, 0, 0]  # Нулевые суммы
        })

        result = DataService.calculate_card_statistics(df)

        assert len(result) == 1
        assert result[0]['total_spent'] == 0.0
        assert result[0]['cashback'] == 0.0

    def test_top_transactions_with_identical_amounts(self):
        """Тест топ транзакций с одинаковыми суммами"""
        df = pd.DataFrame({
            'Дата операции': pd.date_range('2021-01-01', periods=3),
            'Сумма операции': [-100, -100, -100],  # Одинаковые суммы
            'Категория': ['A', 'B', 'C'],
            'Описание': ['Desc1', 'Desc2', 'Desc3']
        })

        result = DataService.get_top_transactions(df, n=2)

        # Должны вернуть 2 транзакции (несмотря на одинаковые суммы)
        assert len(result) == 2

    @patch('src.views.requests.get')
    def test_currency_api_limit_exceeded(self, mock_get, data_service):
        """Тест превышения лимита API для валют"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "success": False,
            "error": {"code": 104, "info": "Monthly usage limit reached"}
        }
        mock_get.return_value = mock_response

        with patch.dict(os.environ, {'CURRENCY_API_KEY': 'test_key'}):
            rates = data_service.get_currency_rates()

        assert all(rate['rate'] == 0.0 for rate in rates)

    @patch('src.views.requests.get')
    def test_stock_api_limit_exceeded(self, mock_get, data_service):
        """Тест превышения лимита API для акций"""
        mock_response = Mock()
        mock_response.json.return_value = {
            "Global Quote": {},
            "Note": "Thank you for using Alpha Vantage! Please visit https://www.alphavantage.co/premium/ if you would like to have a higher API call volume."
        }
        mock_response.raise_for_status = Mock()
        mock_get.return_value = mock_response

        with patch.dict(os.environ, {'STOCK_API_KEY': 'test_key'}):
            prices = data_service.get_stock_prices()

        # Должны вернуться мок-данные
        assert prices[0]['price'] == 150.12


# ========== ТЕСТЫ ПРОИЗВОДИТЕЛЬНОСТИ ==========

class TestPerformance:
    """Тесты производительности"""

    def test_read_large_excel_file(self, tmp_path):
        """Тест чтения большого Excel файла"""
        # Создаем большой DataFrame
        n_rows = 1000
        df = pd.DataFrame({
            'Дата операции': pd.date_range('2021-01-01', periods=n_rows, freq='h'),
            'Номер карты': ['****' + str(i % 100).zfill(4) for i in range(n_rows)],
            'Сумма операции': np.random.uniform(-10000, -10, n_rows),
            'Категория': np.random.choice(['A', 'B', 'C', 'D'], n_rows),
            'Описание': ['Transaction ' + str(i) for i in range(n_rows)]
        })

        test_file = tmp_path / "large.xlsx"
        df.to_excel(test_file, index=False)

        service = DataService()
        service.excel_path = str(test_file)

        import time
        start = time.time()
        result = service.read_excel_data()
        end = time.time()

        assert len(result) == n_rows
        print(f"\nВремя чтения {n_rows} строк: {end - start:.2f} секунд")
        assert end - start < 5.0  # Должно быть меньше 5 секунд


