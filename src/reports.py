import pandas as pd



def generate_excel_report(df: pd.DataFrame, output_path: str = "report.xlsx"):
    """Генерирует Excel отчет с транзакциями"""

    if df.empty:
        print("Нет данных для отчета")
        return


    try:
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            # Основной лист с транзакциями
            df.to_excel(writer, sheet_name='Транзакции', index=False)

            # Сводный лист
            summary_df = generate_summary_dataframe(df)
            if not summary_df.empty:
                summary_df.to_excel(writer, sheet_name='Сводка', index=False)

            # Автонастройка ширины колонок
            worksheet = writer.sheets['Транзакции']

            for column in worksheet.columns:
                max_length = 0
                column_letter = column[0].column_letter  # Буква колонки

                # Ищем максимальную длину значения в колонке
                for cell in column:
                    try:
                        if cell.value:
                            cell_length = len(str(cell.value))
                            max_length = max(max_length, cell_length)
                    except:
                        continue

                # Устанавливаем ширину с небольшим запасом
                adjusted_width = min(max_length + 2, 50)
                worksheet.column_dimensions[column_letter].width = adjusted_width

        print(f"Отчет успешно сохранен: {output_path}")

    except Exception as e:
        print(f"Ошибка при создании отчета: {e}")


def generate_summary_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Создает сводную таблицу"""
    if df.empty:
        return pd.DataFrame()

    summary_data = {
        'Показатель': ['Всего транзакций', 'Общая сумма', 'Средняя сумма',
                       'Максимальная сумма', 'Минимальная сумма'],
        'Значение': [
            len(df),
            df['Сумма'].sum(),
            df['Сумма'].mean(),
            df['Сумма'].max(),
            df['Сумма'].min()
        ]
    }

    return pd.DataFrame(summary_data)