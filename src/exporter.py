
import pandas as pd
from pathlib import Path
from openpyxl import load_workbook
from src.config import OUTPUT_EXCEL, OUTPUT_CSV


def export_to_excel(
    dataframe: pd.DataFrame,
    output_path: Path | None = None,
) -> Path:
    if output_path is None:
        output_path = OUTPUT_EXCEL

    output_path.parent.mkdir(parents=True, exist_ok=True)

    dataframe = dataframe.copy()

    # Store phone numbers as text in Excel.
    if "phone" in dataframe.columns:
        dataframe["phone"] = dataframe["phone"].astype("string")

    dataframe.to_excel(output_path, index=False)

    # Apply text format to the phone column.
    workbook = load_workbook(output_path)
    worksheet = workbook.active

    if "phone" in dataframe.columns:
        phone_column = dataframe.columns.get_loc("phone") + 1

        for row in range(2, worksheet.max_row + 1):
            cell = worksheet.cell(row=row, column=phone_column)
            cell.number_format = "@"

    workbook.save(output_path)

    return output_path


def export_to_csv(
    dataframe: pd.DataFrame,
    output_path: Path | None = None,
) -> Path:
    if output_path is None:
        output_path = OUTPUT_CSV

    output_path.parent.mkdir(parents=True, exist_ok=True)

    dataframe.to_csv(
        output_path,
        index=False,
        encoding="utf-8-sig",
    )

    return output_path


def export_data(dataframe: pd.DataFrame) -> dict:
    excel_path = export_to_excel(dataframe)
    csv_path = export_to_csv(dataframe)

    return {
        "excel": excel_path,
        "csv": csv_path,
    }
