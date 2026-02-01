
import json
import sys

from src.views import DataService, get_main_data


def print_summary(result: dict):
    """Выводит сводку результатов"""
    print("\n" + "=" * 60)
    print("СВОДКА РЕЗУЛЬТАТОВ")
    print("=" * 60)

    print(f"Приветствие: {result['greeting']}")

    if result['cards']:
        print(f"\n💳 Статистика по картам ({len(result['cards'])}):")
        for card in result['cards']:
            print(f"  Карта *{card['last_digits']}:")
            print(f"    Всего операций: {card['total_spent']} руб.")
            print(f"    Кэшбэк: {card['cashback']} руб.")

    if result['top_transactions']:
        print(f"\n📊 Топ-5 транзакций:")
        for i, trans in enumerate(result['top_transactions'], 1):
            sign = "" if trans['amount'] >= 0 else "-"
            print(f"  {i}. {trans['date']}: {sign}{abs(trans['amount']):.2f} руб.")
            print(f"     Категория: {trans['category']}")
            if trans['description']:
                print(f"     Описание: {trans['description']}")

    if result['currency_rates']:
        print(f"\n💰 Курсы валют:")
        for rate in result['currency_rates']:
            print(f"  1 {rate['currency']} = {rate['rate']} руб.")

    if result['stock_prices']:
        print(f"\n📈 Цены акций:")
        for stock in result['stock_prices']:
            print(f"  {stock['stock']}: ${stock['price']}")

    print("=" * 60)


def test_cashback_analysis():
    """Тестирование анализа кэшбэка с реальными данными"""
    print("=" * 60)
    print("АНАЛИЗ ВЫГОДНОСТИ КАТЕГОРИЙ ПОВЫШЕННОГО КЭШБЭКА")
    print("=" * 60)

    service = DataService()

    # Анализ за конкретный месяц
    year = 2021
    month = 12

    print(f"\n📅 Анализ за {month:02d}.{year}:")
    print("-" * 40)

    result = service.get_cashback_analysis(year, month)

    if result:
        print("💰 Фактический кэшбэк по категориям:")
        print("-" * 40)

        total_cashback = sum(result.values())

        for category, cashback in result.items():
            percentage = (cashback / total_cashback * 100) if total_cashback > 0 else 0
            print(f"  {category}: {cashback:.2f} руб. ({percentage:.1f}%)")

        print("-" * 40)
        print(f"  Всего кэшбэка за месяц: {total_cashback:.2f} руб.")
        print(f"  Категорий с кэшбэком: {len(result)}")

        # Топ категорий для повышенного кэшбэка
        print(f"\n🎯 Рекомендуемые категории для повышенного кэшбэка:")

        top_categories = dict(list(result.items())[:3])
        for i, (category, cashback) in enumerate(top_categories.items(), 1):
            print(f"  {i}. {category} - кэшбэк: {cashback:.2f} руб.")

        # JSON ответ в соответствии с заданием
        print(f"\n" + "=" * 60)
        print("JSON ОТВЕТ")
        print("=" * 60)

        # Форматируем JSON как в задании (без копеек)
        json_response = {category: int(cashback) for category, cashback in result.items()}

        # Красивый вывод JSON
        import json
        json_output = json.dumps(json_response, ensure_ascii=False, indent=2)
        print(json_output)

    else:
        print("⚠️ Нет данных о кэшбэке за указанный период")

        # Пустой JSON ответ
        print(f"\n" + "=" * 60)
        print("JSON ОТВЕТ")
        print("=" * 60)
        print("{}")

    print("=" * 60)


def run_reports():
    """Запуск системы отчетов"""
    from src.reports import print_report_summary, spending_by_category

    print("=" * 60)
    print("СИСТЕМА ОТЧЕТОВ ПО ТРАНЗАКЦИЯМ")
    print("=" * 60)

    # Загружаем данные
    service = DataService()
    df = service.read_excel_data()

    if df.empty:
        print("❌ Не удалось загрузить данные")
        return

    print(f"✅ Загружено {len(df)} транзакций")

    # Пример анализа категории 1
    category = "Супермаркеты"
    date = "2021-12-31"
    print(f"\n📊 Анализ трат по категории: '{category}' (дата: {date})")
    print("-" * 50)

    result = spending_by_category(df, category, date)

    if result.get('status') == 'success':
        # Выводим сводку
        print_report_summary(result)
    else:
        print(f"\n❌ Ошибка: {result.get('message', 'Неизвестная ошибка')}")

    # Пример анализа категории 2
    print(f"\n{'=' * 60}")
    category = "Транспорт"
    date = "2021-12-31"
    print(f"📊 Анализ трат по категории: '{category}' (дата: {date})")
    print('=' * 60)

    result = spending_by_category(df, category, date)

    if result.get('status') == 'success':
        # Выводим сводку
        print_report_summary(result)

        # Дополнительная информация
        summary = result.get('summary', {})
        if summary:
            print(f"\n📋 Дополнительная информация:")
            print(f"   Дата анализа: {result.get('analysis_date')}")
            print(
                f"   Период анализа: {result.get('analysis_period', {}).get('start')} - {result.get('analysis_period', {}).get('end')}")
            print(f"   Отчет сгенерирован: {result.get('report_generated')}")
    else:
        print(f"\n❌ Ошибка: {result.get('message', 'Неизвестная ошибка')}")

    # Пример анализа категории 3 (текущая дата)
    print(f"\n{'=' * 60}")
    category = "Рестораны"
    print(f"📊 Анализ трат по категории: '{category}' (текущая дата)")
    print('=' * 60)

    result = spending_by_category(df, category)  # Без даты - используется текущая дата

    if result.get('status') == 'success':
        # Выводим сводку
        print_report_summary(result)
    else:
        print(f"\n❌ Ошибка: {result.get('message', 'Неизвестная ошибка')}")

    # Пример с несуществующей категорией
    print(f"\n{'=' * 60}")
    category = "Кино"
    print(f"📊 Анализ трат по категории: '{category}' (дата: {date})")
    print('=' * 60)

    result = spending_by_category(df, category, date)

    if result.get('status') == 'success':
        if result.get('monthly_data'):
            print_report_summary(result)
        else:
            print(f"\nℹ️ {result.get('message', 'Нет данных')}")
    else:
        print(f"\n❌ Ошибка: {result.get('message', 'Неизвестная ошибка')}")

    print("\n" + "=" * 60)
    print("✅ Анализ завершен")
    print("=" * 60)


def main():
    # Проверяем аргументы командной строки
    if len(sys.argv) > 1 and sys.argv[1] in ['--help', '-h']:
        print("Использование:")
        print("  python main.py [дата]")
        print("\nПримеры:")
        print("  python main.py")
        print("  python main.py \"2021-12-31 23:59:59\"")
        print("  python main.py \"31.12.2021 23:59:59\"")
        print("\nФорматы дат:")
        print("  YYYY-MM-DD HH:MM:SS")
        print("  DD-MM-YYYY HH:MM:SS")
        print("  YYYY.MM.DD HH:MM:SS")
        print("  DD.MM.YYYY HH:MM:SS")
        return

    # Определяем дату
    if len(sys.argv) > 1:
        date_str = sys.argv[1]
    else:
        date_str = "2021-09-30 23:59:59"

    print("=" * 60)
    print("АНАЛИЗ ТРАНЗАКЦИЙ И ФИНАНСОВЫХ ДАННЫХ")
    print("=" * 60)
    print(f"Используемая дата: {date_str}")

    result = get_main_data(date_str)

    # Выводим JSON
    print("\n" + "=" * 60)
    print("JSON ОТВЕТ")
    print("=" * 60)
    print(json.dumps(result, ensure_ascii=False, indent=2))

    # Выводим красивую сводку
    print_summary(result)

    test_cashback_analysis()

    run_reports()


    # Информация о проекте
    print("\n" + "=" * 60)
    print("ИНФОРМАЦИЯ О ПРОЕКТЕ")
    print("=" * 60)
    print("Поддерживаемые форматы дат:")
    print("  • YYYY-MM-DD HH:MM:SS  (2021-12-31 23:59:59)")
    print("  • DD-MM-YYYY HH:MM:SS  (31-12-2021 23:59:59)")
    print("  • YYYY.MM.DD HH:MM:SS  (2021.12.31 23:59:59)")
    print("  • DD.MM.YYYY HH:MM:SS  (31.12.2021 23:59:59)")
    print("\nИспользование:")
    print("  python main.py [дата]")
    print("  python main.py --help  # для справки")




if __name__ == "__main__":
    main()