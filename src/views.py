
from typing import Dict
from datetime import datetime
from .services import DataService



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