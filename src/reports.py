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

            for column_cells in worksheet.columns:
                if not column_cells:
                    continue

                max_length = 0
                column_letter = column_cells[0].column_letter

                for cell in column_cells:
                    cell_value = cell.value
                    if cell_value is not None:
                        # Безопасное преобразование
                        text_length = len(str(cell_value)) if cell_value is not None else 0
                        max_length = max(max_length, text_length)

                # Устанавливаем ширину с ограничениями
                if max_length > 0:
                    adjusted_width = min(
                        max(max_length, len(str(column_cells[0].value)) if column_cells[0].value else 0) + 2, 50)
                    worksheet.column_dimensions[column_letter].width = adjusted_width

            print(f"✅ Отчет успешно сохранен: {output_path}")

    except (IOError, PermissionError, FileNotFoundError) as e:
        print(f"❌ Ошибка файловой системы: {e}")
    except Exception as e:
        print(f"❌ Неожиданная ошибка: {e}")


def generate_summary_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Создает сводную таблицу"""
    if df.empty or 'Сумма операции' not in df.columns:
        return pd.DataFrame()

    try:
        summary_data = {
            'Показатель': [
                'Всего транзакций',
                'Общая сумма операций',
                'Средняя сумма операции',
                'Максимальная сумма',
                'Минимальная сумма',
                'Количество карт',
                'Наиболее частая категория'
            ],
            'Значение': [
                len(df),
                round(df['Сумма операции'].sum(), 2),
                round(df['Сумма операции'].mean(), 2),
                round(df['Сумма операции'].max(), 2),
                round(df['Сумма операции'].min(), 2),
                df['Номер карты'].nunique() if 'Номер карты' in df.columns else 0,
                df['Категория'].mode().iloc[0] if 'Категория' in df.columns and not df[
                    'Категория'].mode().empty else 'Не указана'
            ]
        }

        return pd.DataFrame(summary_data)

    except (KeyError, ValueError, AttributeError) as e:
        print(f"Ошибка при создании сводной таблицы: {e}")
        return pd.DataFrame()
    