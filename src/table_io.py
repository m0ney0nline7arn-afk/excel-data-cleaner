"""In-memory table import with explicit parsing options."""

import csv
import io
import zipfile
from pathlib import Path

import pandas as pd

MAX_BYTES = 25 * 1024 * 1024
MAX_ROWS = 200_000
MAX_COLUMNS = 500


class TableError(ValueError):
    """A user-facing table validation error."""


def _check_file(data: bytes, name: str) -> str:
    extension = Path(name).suffix.lower()
    if extension not in {".csv", ".xlsx"}:
        raise ValueError("Поддерживаются файлы CSV и XLSX.")
    if not data or len(data) > MAX_BYTES:
        raise ValueError("Файл пуст или превышает 25 МБ.")
    if extension == ".xlsx":
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as archive:
                names = archive.namelist()
                if "xl/workbook.xml" not in names or sum(i.file_size for i in archive.infolist()) > 200 * 1024 * 1024:
                    raise ValueError("Некорректная или слишком большая книга Excel.")
        except zipfile.BadZipFile as exc:
            raise ValueError("Не удалось прочитать книгу XLSX.") from exc
    return extension


def sheet_names(data: bytes, name: str) -> list[str]:
    """Return available worksheets without writing the upload to disk."""
    if _check_file(data, name) == ".csv":
        return []
    try:
        with pd.ExcelFile(io.BytesIO(data), engine="openpyxl") as book:
            return list(book.sheet_names)
    except Exception as exc:
        raise ValueError("Не удалось прочитать список листов Excel.") from exc


def read_table(data: bytes, name: str, *, sheet: str | int = 0,
               header: int = 1, encoding: str = "auto", separator: str = "auto") -> pd.DataFrame:
    """Read a table, preserving textual identifiers and validating its header."""
    extension = _check_file(data, name)
    if header < 1:
        raise ValueError("Номер строки заголовков должен быть положительным.")
    try:
        if extension == ".csv":
            if encoding == "auto":
                try:
                    text = data.decode("utf-8-sig")
                except UnicodeDecodeError:
                    text = data.decode("cp1251")
            else:
                text = data.decode(encoding)
            if separator == "auto":
                try:
                    sample = "\n".join(text.splitlines()[header - 1:])[:8192]
                    delimiter = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
                except csv.Error:
                    delimiter = ","
            else:
                delimiter = separator
            raw = pd.read_csv(io.StringIO(text), sep=delimiter, header=None, dtype=str,
                              keep_default_na=False, skip_blank_lines=False, skiprows=header - 1,
                              nrows=MAX_ROWS + 2)
            header = 1
        else:
            raw = pd.read_excel(io.BytesIO(data), sheet_name=sheet, header=None, dtype=object,
                                keep_default_na=False, engine="openpyxl", nrows=MAX_ROWS + header + 1)
        if len(raw) < header or raw.shape[1] == 0:
            raise TableError("Строка заголовков отсутствует.")
        if raw.shape[1] > MAX_COLUMNS or len(raw) - header > MAX_ROWS:
            raise TableError("Превышен предел 200 000 строк или 500 столбцов.")
        names = [str(v).strip() for v in raw.iloc[header - 1]]
        if any(not n for n in names) or len(names) != len(set(names)):
            raise TableError("Заголовки должны быть непустыми и уникальными.")
        result = raw.iloc[header:].copy().reset_index(drop=True)
        result.columns = names
        return result
    except TableError:
        raise
    except Exception as exc:
        raise ValueError("Не удалось прочитать таблицу. Проверьте формат и параметры импорта.") from exc
