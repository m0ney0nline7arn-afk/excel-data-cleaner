
import re

import pandas as pd

from src.config import COLUMN_ALIASES, REQUIRED_COLUMNS


def normalize_column_name(column_name: str) -> str:
    """Normalize one column name."""

    normalized_name = str(column_name).strip().lower()

    # Convert separators to spaces for alias matching.
    alias_key = re.sub(r"[^a-z0-9]+", " ", normalized_name)
    alias_key = re.sub(r"\s+", " ", alias_key).strip()

    if alias_key in COLUMN_ALIASES:
        return COLUMN_ALIASES[alias_key]

    # Convert unknown column names to snake_case.
    normalized_name = re.sub(r"[^a-z0-9]+", "_", normalized_name)
    normalized_name = normalized_name.strip("_")

    return normalized_name

def normalize_columns(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Normalize all column names in a DataFrame."""

    dataframe = dataframe.copy()

    normalized_columns = [
        normalize_column_name(column)
        for column in dataframe.columns
    ]

    if len(normalized_columns) != len(set(normalized_columns)):
        raise ValueError(
            "Duplicate columns detected after normalization."
        )

    dataframe.columns = normalized_columns

    return dataframe


def validate_dataframe(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Validate the structure of a DataFrame."""

    if dataframe.empty and len(dataframe.columns) == 0:
        raise ValueError("The input table has no columns.")

    dataframe = normalize_columns(dataframe)

    missing_columns = REQUIRED_COLUMNS - set(dataframe.columns)

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {sorted(missing_columns)}"
        )

    return dataframe


def validate_all_data(loaded_data: dict) -> dict:
    """Validate all loaded DataFrames."""

    validated_data = {}

    for file_name, dataframe in loaded_data.items():
        try:
            validated_dataframe = validate_dataframe(dataframe)

        except ValueError as error:
            raise ValueError(
                f"Validation failed for '{file_name}': {error}"
            ) from error

        validated_data[file_name] = validated_dataframe

    return validated_data
