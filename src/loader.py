
import pandas as pd

from pathlib import Path

from src.config import INPUT_DIR, SUPPORTED_FORMATS


def find_input_files():
    """Find all supported files in the input directory."""

    files = []

    for file_path in INPUT_DIR.iterdir():
        if file_path.is_file() and file_path.suffix.lower() in SUPPORTED_FORMATS:
            files.append(file_path)

    return files


def read_csv_file(file_path):
    encodings = [
        "utf-8-sig",
        "utf-8",
        "cp1251",
        "latin1",
    ]

    # Сначала проверяем, полностью ли пустой файл.
    if file_path.stat().st_size == 0:
        raise ValueError(
            f"CSV file is empty: {file_path}"
        )

    last_error = None

    for encoding in encodings:
        try:
            dataframe = pd.read_csv(
                file_path,
                encoding=encoding,
                sep=None,
                engine="python",
            )
            return dataframe

        except pd.errors.EmptyDataError as error:
            raise ValueError(
                f"CSV file is empty: {file_path}"
            ) from error

        except UnicodeDecodeError as error:
            last_error = error

    raise UnicodeError(
        f"Unable to decode CSV file: {file_path}"
    ) from last_error


def load_file(file_path: Path):
    """Load a CSV or Excel file into a pandas DataFrame."""

    file_extension = file_path.suffix.lower()

    if file_extension == ".csv":
        return read_csv_file(file_path)

    if file_extension == ".xlsx":
        return pd.read_excel(file_path)

    raise ValueError(f"Unsupported file format: {file_extension}")


def load_all_files():
    """Load all supported files from the input directory."""

    files = find_input_files()

    if not files:
        raise FileNotFoundError("No supported CSV or XLSX files found in input directory.")

    loaded_data = {}

    for file_path in files:
        dataframe = load_file(file_path)
        loaded_data[file_path.name] = dataframe

    return loaded_data
