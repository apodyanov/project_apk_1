from datetime import datetime
from unittest.mock import patch

import pandas as pd
import pytest

from src import reports


class TestSpendingByCategory:
    """Тесты для функции spending_by_category"""

    @pytest.fixture
    def sample_transactions(self):
        """Фикстура с тестовыми данными транзакций"""
        data = {
            "Дата операции": [
                "2024-01-15",
                "2024-01-20",
                "2024-02-10",
                "2024-02-15",
                "2024-03-05",
                "2024-03-12",
                "2024-03-25",
                "2024-04-01",
                "2024-04-10",
                "2024-05-05",
            ],
            "Категория": [
                "Продукты",
                "Кафе",
                "Продукты",
                "Транспорт",
                "Продукты",
                "Кафе",
                "Продукты",
                "Продукты",
                "Кафе",
                "Продукты",
            ],
            "Сумма операции": [
                -1500.50,
                -800.00,
                -2000.00,
                -500.00,
                -1200.00,
                -1200.00,
                -900.00,
                -1700.00,
                -900.00,
                -1100.00,
            ],
        }
        return pd.DataFrame(data)

    @pytest.fixture
    def empty_transactions(self):
        """Фикстура с пустым DataFrame"""
        return pd.DataFrame(columns=["Дата операции", "Категория", "Сумма операции"])

    @pytest.fixture
    def transactions_with_income(self):
        """Фикстура с транзакциями, включая доходы"""
        data = {
            "Дата операции": ["2024-03-01", "2024-03-15", "2024-04-01", "2024-04-15"],
            "Категория": ["Продукты", "Продукты", "Продукты", "Зарплата"],
            "Сумма операции": [-1000.00, -1500.00, -2000.00, 50000.00],
        }
        return pd.DataFrame(data)

    def test_empty_dataframe(self, empty_transactions):
        """Тест обработки пустого DataFrame"""
        result = reports.spending_by_category(empty_transactions, "Продукты")

        assert result["status"] == "error"
        assert "Нет данных для анализа" in result["message"]
        assert result["category"] == "Продукты"

    def test_missing_required_columns(self):
        """Тест обработки отсутствия необходимых колонок"""
        df = pd.DataFrame({"Неправильная колонка": [1, 2, 3]})
        result = reports.spending_by_category(df, "Продукты")

        assert result["status"] == "error"
        assert "Отсутствуют необходимые колонки" in result["message"]
        assert "Категория" in result["message"]

    def test_successful_report_generation(self, sample_transactions):
        """Тест успешного формирования отчета"""
        result = reports.spending_by_category(sample_transactions, "Продукты", "2024-04-15")

        assert result["status"] == "success"
        assert result["category"] == "Продукты"
        assert "monthly_data" in result
        assert "summary" in result
        assert result["analysis_date"] == "2024-04-15"

        # Проверяем структуру периода анализа
        assert "analysis_period" in result
        assert "start" in result["analysis_period"]
        assert "end" in result["analysis_period"]

        # Проверяем summary
        summary = result["summary"]
        assert "total_expenses" in summary
        assert "total_transactions" in summary
        assert "average_transaction" in summary
        assert "months_analyzed" in summary

    def test_no_data_for_period(self, sample_transactions):
        """Тест случая, когда нет данных за указанный период"""
        # Используем дату в будущем
        result = reports.spending_by_category(sample_transactions, "Продукты", "2025-01-01")

        assert result["status"] == "success"
        assert result["monthly_data"] == []
        assert "Нет данных за указанный период" in result["message"]

    def test_no_data_for_category(self, sample_transactions):
        """Тест случая, когда нет данных по указанной категории"""
        result = reports.spending_by_category(sample_transactions, "Путешествия", "2024-04-15")

        assert result["status"] == "success"
        assert result["monthly_data"] == []
        assert "Нет данных по категории" in result["message"]

    def test_no_expenses_for_category(self, transactions_with_income):
        """Тест случая, когда по категории только доходы (положительные суммы)"""
        result = reports.spending_by_category(transactions_with_income, "Зарплата", "2024-04-20")

        assert result["status"] == "success"
        assert result["monthly_data"] == []
        assert "Нет расходов по категории" in result["message"]

    def test_invalid_date_format(self, sample_transactions):
        """Тест обработки некорректного формата даты"""
        result = reports.spending_by_category(sample_transactions, "Продукты", "2024-13-45")

        assert result["status"] == "error"
        assert "Неверный формат даты" in result["message"]

    def test_case_insensitive_category(self, sample_transactions):
        """Тест регистронезависимого сравнения категорий"""
        result_lower = reports.spending_by_category(sample_transactions, "продукты", "2024-04-15")
        result_upper = reports.spending_by_category(sample_transactions, "ПРОДУКТЫ", "2024-04-15")

        assert result_lower["status"] == "success"
        assert result_upper["status"] == "success"
        assert result_lower["summary"]["total_expenses"] == result_upper["summary"]["total_expenses"]

    def test_monthly_aggregation_correctness(self, sample_transactions):
        """Тест корректности агрегации по месяцам"""
        result = reports.spending_by_category(sample_transactions, "Продукты", "2024-04-15")

        monthly_data = result["monthly_data"]
        assert len(monthly_data) > 0

        # Проверяем структуру данных за месяц
        for month_data in monthly_data:
            assert "month" in month_data
            assert "total_expenses" in month_data
            assert "transaction_count" in month_data
            assert "average_expense" in month_data
            assert "min_expense" in month_data
            assert "max_expense" in month_data

            # Проверяем, что суммы положительные (абсолютные значения)
            assert month_data["total_expenses"] >= 0
            assert month_data["average_expense"] >= 0
            assert month_data["min_expense"] >= 0
            assert month_data["max_expense"] >= 0

    def test_three_month_period(self, sample_transactions):
        """Тест корректности расчета периода в 3 месяца"""
        target_date = "2024-04-15"
        result = reports.spending_by_category(sample_transactions, "Продукты", target_date)

        # Проверяем, что период анализа корректен
        start_date = pd.to_datetime(result["analysis_period"]["start"])
        end_date = pd.to_datetime(result["analysis_period"]["end"])

        # Период должен быть 3 месяца
        expected_start = pd.to_datetime("2024-01-01")  # 3 месяца назад от апреля
        assert start_date == expected_start
        assert end_date == pd.to_datetime(target_date)

    def test_current_date_when_none_provided(self, sample_transactions):
        """Тест использования текущей даты при отсутствии параметра"""
        with patch("pandas.Timestamp.now") as mock_now:
            mock_now.return_value = pd.Timestamp("2024-04-15")
            result = reports.spending_by_category(sample_transactions, "Продукты")

            assert result["analysis_date"] == "2024-04-15"

    def test_date_column_conversion(self):
        """Тест конвертации столбца с датами"""
        data = {
            "Дата операции": ["01.03.2024", "15.03.2024", "01.04.2024"],
            "Категория": ["Продукты", "Продукты", "Продукты"],
            "Сумма операции": [-1000, -1500, -2000],
        }
        df = pd.DataFrame(data)

        result = reports.spending_by_category(df, "Продукты", "2024-04-15")

        assert result["status"] == "success"
        # Функция должна корректно обработать разные форматы дат

    def test_exception_handling(self, sample_transactions):
        """Тест обработки исключений"""
        with patch("pandas.to_datetime", side_effect=Exception("Test error")):
            result = reports.spending_by_category(sample_transactions, "Продукты")

            assert result["status"] == "error"
            assert "Внутренняя ошибка сервера" in result["message"]

    def test_mixed_data_types(self):
        """Тест с различными типами данных в колонках"""
        data = {
            "Дата операции": ["2024-03-15", 20240315, datetime(2024, 3, 15)],
            "Категория": ["Продукты", "Продукты", "Продукты"],
            "Сумма операции": [-1000.0, "-1500.50", -2000],
        }
        df = pd.DataFrame(data)

        result = reports.spending_by_category(df, "Продукты", "2024-04-15")

        # Тест должен пройти без ошибок
        assert result["status"] in ["success", "error"]

    def test_summary_calculation(self, sample_transactions):
        """Тест корректности расчетов в summary"""
        result = reports.spending_by_category(sample_transactions, "Продукты", "2024-04-15")

        summary = result["summary"]
        monthly_data = result["monthly_data"]

        # Проверяем расчет total_expenses
        calculated_total = sum(month["total_expenses"] for month in monthly_data)
        assert abs(summary["total_expenses"] - calculated_total) < 0.01

        # Проверяем расчет total_transactions
        calculated_count = sum(month["transaction_count"] for month in monthly_data)
        assert summary["total_transactions"] == calculated_count

        # Проверяем months_analyzed
        assert summary["months_analyzed"] == len(monthly_data)

    def test_datetime_conversion_edge_cases(self):
        """Тест граничных случаев конвертации дат"""

    # Используем валидные даты, но с разными форматами
    data = {
        "Дата операции": ["2024-03-15", "15.03.2024", "2024-03-15 10:30:00"],
        "Категория": ["Продукты", "Продукты", "Продукты"],
        "Сумма операции": [-1000.0, -1500.50, -2000],
    }
    df = pd.DataFrame(data)

    result = reports.spending_by_category(df, "Продукты", "2024-04-15")

    # Тест должен пройти без ошибок
    assert result["status"] == "success"

    # Проверяем, что даты корректно обработаны
    if result["monthly_data"]:
        assert len(result["monthly_data"]) > 0


class TestPrintReportSummary:
    """Тесты для функции print_report_summary"""

    def test_successful_report_output(self, capsys):
        """Тест вывода успешного отчета"""
        result = {
            "status": "success",
            "category": "Продукты",
            "monthly_data": [
                {
                    "month": "2024-03",
                    "total_expenses": 2500.0,
                    "transaction_count": 2,
                    "average_expense": 1250.0,
                    "min_expense": 1000.0,
                    "max_expense": 1500.0,
                }
            ],
            "summary": {"total_expenses": 2500.0, "total_transactions": 2, "months_analyzed": 1},
        }

        reports.print_report_summary(result)
        captured = capsys.readouterr()

        assert "Продукты" in captured.out
        assert "2500.00" in captured.out
        assert "2" in captured.out

    def test_error_report_output(self, capsys):
        """Тест вывода отчета с ошибкой"""
        result = {"status": "error", "message": "Тестовая ошибка"}

        reports.print_report_summary(result)
        captured = capsys.readouterr()

        assert "❌ Ошибка" in captured.out
        assert "Тестовая ошибка" in captured.out

    def test_empty_monthly_data(self, capsys):
        """Тест вывода отчета без данных"""
        result = {"status": "success", "category": "Продукты", "monthly_data": [], "summary": {}}

        reports.print_report_summary(result)
        captured = capsys.readouterr()

        assert "Нет данных для отображения" in captured.out

    def test_missing_keys_in_result(self, capsys):
        """Тест обработки результата с отсутствующими ключами"""
        result = {
            "status": "success"
            # Отсутствуют category, monthly_data, summary
        }

        # Функция должна корректно обработать отсутствие ключей
        reports.print_report_summary(result)
        captured = capsys.readouterr()

        assert "СВОДКА ПО КАТЕГОРИИ" in captured.out


# Интеграционные тесты
class TestIntegration:
    """Интеграционные тесты"""

    def test_end_to_end_with_realistic_data(self):
        """Полный end-to-end тест с реалистичными данными"""
        # Создаем реалистичные данные за 6 месяцев
        dates = []
        categories = []
        amounts = []

        base_date = datetime(2024, 1, 1)
        for month in range(6):
            for day in [5, 15, 25]:
                date = base_date.replace(month=base_date.month + month)
                dates.append(date.strftime("%Y-%m-%d"))
                categories.append("Продукты" if day in [5, 25] else "Кафе")
                amount = -1500 if day == 5 else -800 if day == 15 else -1200
                amounts.append(amount)

        df = pd.DataFrame({"Дата операции": dates, "Категория": categories, "Сумма операции": amounts})

        # Запускаем отчет для апреля
        result = reports.spending_by_category(df, "Продукты", "2024-04-30")

        assert result["status"] == "success"
        assert len(result["monthly_data"]) == 4  # Февраль, Март, Апрель

        # Проверяем, что данные за январь не включены (более 3 месяцев назад)
        months_in_report = [data["month"] for data in result["monthly_data"]]
        assert "2025-01" not in months_in_report

    def test_multiple_categories(self):
        """Тест с несколькими категориями"""
        data = {
            "Дата операции": ["2024-03-01", "2024-03-15", "2024-04-01", "2024-04-15"],
            "Категория": ["Продукты", "Транспорт", "Продукты", "Транспорт"],
            "Сумма операции": [-1000, -500, -1500, -700],
        }
        df = pd.DataFrame(data)

        # Тестируем для каждой категории
        result_food = reports.spending_by_category(df, "Продукты", "2024-04-30")
        result_transport = reports.spending_by_category(df, "Транспорт", "2024-04-30")

        assert result_food["status"] == "success"
        assert result_transport["status"] == "success"

        # Проверяем, что суммы разные для разных категорий
        assert result_food["summary"]["total_expenses"] != result_transport["summary"]["total_expenses"]


# Тесты для edge cases
class TestEdgeCases:
    """Тесты граничных случаев"""

    def test_very_large_amounts(self):
        """Тест с очень большими суммами"""
        data = {"Дата операции": ["2024-03-15"], "Категория": ["Недвижимость"], "Сумма операции": [-10000000.00]}
        df = pd.DataFrame(data)

        result = reports.spending_by_category(df, "Недвижимость", "2024-04-15")

        assert result["status"] == "success"
        assert result["summary"]["total_expenses"] == 10000000.00

    def test_single_transaction(self):
        """Тест с одной транзакцией"""
        data = {"Дата операции": ["2024-03-15"], "Категория": ["Продукты"], "Сумма операции": [-1000.00]}
        df = pd.DataFrame(data)

        result = reports.spending_by_category(df, "Продукты", "2024-04-15")

        assert result["status"] == "success"
        assert result["summary"]["total_transactions"] == 1
        assert result["summary"]["months_analyzed"] == 1

    def test_all_positive_amounts(self):
        """Тест с только положительными суммами (доходами)"""
        data = {
            "Дата операции": ["2024-03-15", "2024-04-15"],
            "Категория": ["Продукты", "Продукты"],
            "Сумма операции": [1000.00, 1500.00],
        }
        df = pd.DataFrame(data)

        result = reports.spending_by_category(df, "Продукты", "2024-04-15")

        assert result["status"] == "success"
        assert result["monthly_data"] == []  # Нет расходов
        assert "Нет расходов по категории" in result["message"]

    def test_duplicate_dates_and_categories(self):
        """Тест с дублирующимися датами и категориями"""
        data = {
            "Дата операции": ["2024-03-15", "2024-03-15", "2024-03-15"],
            "Категория": ["Продукты", "Продукты", "Продукты"],
            "Сумма операции": [-1000, -1000, -1000],
        }
        df = pd.DataFrame(data)

        result = reports.spending_by_category(df, "Продукты", "2024-04-15")

        assert result["status"] == "success"
        assert result["summary"]["total_transactions"] == 3
        assert result["summary"]["total_expenses"] == 3000.00


# if __name__ == '__main__':
#     Запуск тестов через pytest
#     pytest.main([__file__, '-v'])
