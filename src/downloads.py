"""Create downloadable files in memory."""

import io
import json

import pandas as pd
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter


def table_bytes(df: pd.DataFrame, fmt: str) -> bytes:
    """Export a table without modifying the original or writing to disk."""
    if fmt == "csv":
        return df.to_csv(index=False).encode("utf-8-sig")
    if fmt != "xlsx":
        raise ValueError("Неизвестный формат экспорта.")
    if len(df) > 1_048_575 or len(df.columns) > 16_384:
        raise ValueError("Таблица превышает предел Excel.")
    output = io.BytesIO()
    try:
        with pd.ExcelWriter(output, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Результат")
            ws = writer.sheets["Результат"]
            for row in ws:
                for cell in row:
                    # Preserve strings as text, including those starting with "=".
                    if isinstance(cell.value, str):
                        cell.data_type = "s"
            ws.freeze_panes = "A2"
            ws.auto_filter.ref = ws.dimensions
            for cell in ws[1]:
                cell.font = Font(bold=True, color="F8FAFC")
                cell.fill = PatternFill("solid", fgColor="1E293B")
            for col in ws.columns:
                width = max((len(str(cell.value)) if cell.value is not None else 0 for cell in col), default=0)
                ws.column_dimensions[get_column_letter(col[0].column)].width = min(55, max(12, width + 2))
    except Exception as exc:
        raise ValueError("Не удалось экспортировать Excel. Проверьте значения и размер таблицы.") from exc
    return output.getvalue()


def report_bytes(report: dict) -> bytes:
    """Export statistics and rules, excluding samples of customer data."""
    clean = {k: v for k, v in report.items() if k not in {"changes_sample", "deleted_sample"}}
    return json.dumps(clean, ensure_ascii=False, indent=2, default=str).encode("utf-8")
