
import logging
from datetime import datetime
from typing import Any, Dict, Optional

import pandas as pd

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def spending_by_category(transactions: pd.DataFrame,
                         category: str,
                         date: Optional[str] = None) -> Dict[str, Any]:
    """
    Возвращает траты по заданной категории за последние три месяца

    Args:
        transactions: DataFrame с транзакциями
        category: Категория для анализа
        date: Дата отсчета (формат 'YYYY-MM-DD'), если None - используется текущая дата

    Returns:
        JSON-ответ с данными о тратах по категории
    """
    try:
        logger.info(f"Запуск отчета 'Траты по категории' для категории '{category}'")

        if transactions.empty:
            logger.warning("Получен пустой DataFrame")
            return {
                "status": "error",
                "message": "Нет данных для анализа",
                "category": category
            }

        # Проверяем необходимые колонки
        required_columns = ['Категория', 'Дата операции', 'Сумма операции']
        missing_columns = [col for col in required_columns if col not in transactions.columns]

        if missing_columns:
            logger.error(f"Отсутствуют необходимые колонки: {missing_columns}")
            return {
                "status": "error",
                "message": f"Отсутствуют необходимые колонки: {', '.join(missing_columns)}",
                "category": category
            }

        # Определяем целевую дату
        if date:
            try:
                target_date = pd.to_datetime(date, format='%Y-%m-%d')
                logger.info(f"Используется указанная дата: {date}")
            except Exception as e:
                logger.error(f"Ошибка парсинга даты {date}: {e}")
                return {
                    "status": "error",
                    "message": f"Неверный формат даты: {date}. Используйте формат YYYY-MM-DD",
                    "category": category
                }
        else:
            target_date = pd.Timestamp.now()
            logger.info("Используется текущая дата")

        # Начало месяца для целевой даты
        start_of_target_month = target_date.replace(day=1, hour=0, minute=0, second=0)

        # Начало периода (3 месяца назад)
        start_of_period = (start_of_target_month - pd.DateOffset(months=3)).replace(day=1)

        logger.info(f"Период анализа: с {start_of_period.date()} по {target_date.date()}")

        # Преобразуем дату если нужно
        if not pd.api.types.is_datetime64_any_dtype(transactions['Дата операции']):
            transactions['Дата операции'] = pd.to_datetime(
                transactions['Дата операции'],
                errors='coerce'
            )

        # Фильтруем по периоду
        mask_period = (transactions['Дата операции'] >= start_of_period) & \
                      (transactions['Дата операции'] <= target_date)
        period_data = transactions[mask_period].copy()

        if period_data.empty:
            logger.warning(f"Нет данных за указанный период: {start_of_period.date()} - {target_date.date()}")
            return {
                "status": "success",
                "category": category,
                "analysis_date": target_date.strftime('%Y-%m-%d'),
                "analysis_period": {
                    "start": start_of_period.strftime('%Y-%m-%d'),
                    "end": target_date.strftime('%Y-%m-%d')
                },
                "message": "Нет данных за указанный период",
                "monthly_data": []
            }

        # Фильтруем по категории
        category_mask = period_data['Категория'].str.lower() == category.lower()
        category_data = period_data[category_mask].copy()

        if category_data.empty:
            logger.info(f"Нет данных по категории '{category}' за указанный период")
            return {
                "status": "success",
                "category": category,
                "analysis_date": target_date.strftime('%Y-%m-%d'),
                "analysis_period": {
                    "start": start_of_period.strftime('%Y-%m-%d'),
                    "end": target_date.strftime('%Y-%m-%d')
                },
                "message": f"Нет данных по категории '{category}' за указанный период",
                "monthly_data": []
            }

        # Фильтруем только расходы (отрицательные суммы)
        expenses_mask = category_data['Сумма операции'] < 0
        expenses_data = category_data[expenses_mask].copy()

        if expenses_data.empty:
            logger.info(f"Нет расходов по категории '{category}' за указанный период")
            return {
                "status": "success",
                "category": category,
                "analysis_date": target_date.strftime('%Y-%m-%d'),
                "analysis_period": {
                    "start": start_of_period.strftime('%Y-%m-%d'),
                    "end": target_date.strftime('%Y-%m-%d')
                },
                "message": f"Нет расходов по категории '{category}' за указанный период",
                "monthly_data": []
            }

        # Группируем по месяцам
        expenses_data['Месяц'] = expenses_data['Дата операции'].dt.to_period('M')

        # Агрегируем данные
        monthly_expenses = expenses_data.groupby('Месяц').agg(
            total_expenses=('Сумма операции', 'sum'),
            transaction_count=('Сумма операции', 'count'),
            average_expense=('Сумма операции', 'mean'),
            min_expense=('Сумма операции', 'min'),
            max_expense=('Сумма операции', 'max')
        ).round(2)

        # Абсолютные значения для сумм
        monthly_expenses['total_expenses'] = monthly_expenses['total_expenses'].abs()
        monthly_expenses['average_expense'] = monthly_expenses['average_expense'].abs()
        monthly_expenses['min_expense'] = monthly_expenses['min_expense'].abs()
        monthly_expenses['max_expense'] = monthly_expenses['max_expense'].abs()

        # Сортируем по месяцам (от новых к старым)
        monthly_expenses = monthly_expenses.sort_index(ascending=False)

        # Конвертируем в список словарей для JSON
        monthly_data = []
        for idx, row in monthly_expenses.iterrows():
            month_data = {
                "month": str(idx),
                "total_expenses": float(row['total_expenses']),
                "transaction_count": int(row['transaction_count']),
                "average_expense": float(row['average_expense']),
                "min_expense": float(row['min_expense']),
                "max_expense": float(row['max_expense'])
            }
            monthly_data.append(month_data)

        # Общая статистика
        total_expenses = monthly_expenses['total_expenses'].sum()
        total_transactions = monthly_expenses['transaction_count'].sum()
        avg_transaction = monthly_expenses['average_expense'].mean()

        # Формируем JSON-ответ
        result = {
            "status": "success",
            "category": category,
            "analysis_date": target_date.strftime('%Y-%m-%d'),
            "analysis_period": {
                "start": start_of_period.strftime('%Y-%m-%d'),
                "end": target_date.strftime('%Y-%m-%d')
            },
            "report_generated": datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
            "monthly_data": monthly_data,
            "summary": {
                "total_expenses": float(total_expenses),
                "total_transactions": int(total_transactions),
                "average_transaction": float(avg_transaction),
                "months_analyzed": len(monthly_data)
            }
        }

        logger.info(f"Отчет успешно сформирован для категории '{category}'")
        logger.info(f"Проанализировано {len(monthly_data)} месяцев")
        logger.info(f"Общие расходы: {total_expenses:.2f}")

        return result

    except Exception as e:
        logger.exception(f"Критическая ошибка при формировании отчета для категории '{category}': {e}")
        return {
            "status": "error",
            "message": f"Внутренняя ошибка сервера: {str(e)}",
            "category": category,
            "analysis_date": date if date else datetime.now().strftime('%Y-%m-%d')
        }


# Вспомогательная функция для вывода сводки
def print_report_summary(result: Dict[str, Any]) -> None:
    """Выводит сводку отчета в консоль"""
    if result.get('status') != 'success':
        print(f"\n❌ Ошибка: {result.get('message', 'Неизвестная ошибка')}")
        return

    category = result.get('category', 'Неизвестная категория')
    monthly_data = result.get('monthly_data', [])
    summary = result.get('summary', {})

    print(f"\n📈 СВОДКА ПО КАТЕГОРИИ: {category}")
    print("=" * 60)

    if not monthly_data:
        print("📊 Нет данных для отображения")
        return

    for month_data in monthly_data:
        month = month_data['month']
        total = month_data['total_expenses']
        count = month_data['transaction_count']
        avg = month_data['average_expense']

        print(f"\n📅 {month}:")
        print(f"   Всего расходов: {total:.2f} руб.")
        print(f"   Количество транзакций: {count}")
        print(f"   Средний чек: {avg:.2f} руб.")
        print(f"   Диапазон: {month_data['min_expense']:.2f} - {month_data['max_expense']:.2f} руб.")

    total_all = summary.get('total_expenses', 0)
    count_all = summary.get('total_transactions', 0)
    months_count = summary.get('months_analyzed', 0)

    print(f"\n" + "=" * 60)
    print(f"📊 ИТОГО за {months_count} месяца(ев):")
    print(f"   Общие расходы: {total_all:.2f} руб.")
    print(f"   Всего транзакций: {count_all}")
    if months_count > 0:
        print(f"   Средний расход в месяц: {total_all / months_count:.2f} руб.")
    print("=" * 60)

    