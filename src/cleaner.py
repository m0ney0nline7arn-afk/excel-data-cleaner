
import re

import pandas as pd


def clean_text(value):
    """Remove unnecessary whitespace from text values."""

    if pd.isna(value):
        return pd.NA

    if not isinstance(value, str):
        return value

    value = re.sub(r"\s+", " ", value)

    value = value.strip()

    if value == "":
        return pd.NA

    return value


def normalize_email(value):
    """Normalize email addresses."""

    value = clean_text(value)

    if pd.isna(value):
        return pd.NA

    return value.lower()


def normalize_phone(value):
    """Keep only digits in phone numbers."""

    value = clean_text(value)

    if pd.isna(value):
        return pd.NA

    value = str(value)

    # Remove decimal suffix from Excel numeric values.
    if re.fullmatch(r"\d+\.0", value):
        value = value[:-2]

    return re.sub(r"\D", "", value)

def remove_summary_rows(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Remove summary rows from imported business data."""

    summary_markers = {
        "итого записей:",
        "общий бюджет:",
    }

    dataframe = dataframe.copy()

    summary_mask = dataframe.apply(
        lambda row: any(
            str(value).strip().casefold() in summary_markers
            for value in row
            if not pd.isna(value)
        ),
        axis=1,
    )

    return dataframe.loc[~summary_mask].copy()

def clean_dataframe(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Clean text values in a DataFrame."""

    dataframe = remove_summary_rows(dataframe)
    dataframe = dataframe.copy()

    for column in dataframe.columns:

        if column == "email":
            dataframe[column] = dataframe[column].apply(normalize_email)

        elif column == "phone":
            dataframe[column] = dataframe[column].apply(normalize_phone)

        else:
            dataframe[column] = dataframe[column].apply(clean_text)

    return dataframe


def is_missing(value) -> bool:
    """Check whether a value is missing."""

    if pd.isna(value):
        return True

    if isinstance(value, str) and value.strip() == "":
        return True

    return False


def remove_duplicates(dataframe: pd.DataFrame) -> pd.DataFrame:
    """
    Remove duplicate records using non-empty email addresses.

    Preserve missing values from duplicate rows.
    Keep the first non-empty value when conflicting values exist.
    Rows without email are always preserved.
    """

    dataframe = dataframe.copy().reset_index(drop=True)

    if "email" not in dataframe.columns:
        return dataframe

    result_rows = []
    email_positions = {}

    for _, row in dataframe.iterrows():

        email = row["email"]

        if is_missing(email):
            result_rows.append(row.to_dict())
            continue

        email = str(email).strip().lower()

        if email not in email_positions:
            email_positions[email] = len(result_rows)
            result_rows.append(row.to_dict())

        else:
            existing_position = email_positions[email]
            existing_row = result_rows[existing_position]

            for column, value in row.items():

                if is_missing(existing_row[column]) and not is_missing(value):
                    existing_row[column] = value

    return pd.DataFrame(result_rows, columns=dataframe.columns)


def clean_all_data(loaded_data: dict) -> dict:
    """Clean all DataFrames while preserving their filenames."""

    cleaned_data = {}

    for file_name, dataframe in loaded_data.items():
        cleaned_data[file_name] = clean_dataframe(dataframe)

    return cleaned_data


def clean_merged_data(dataframe: pd.DataFrame) -> pd.DataFrame:
    """Clean a merged DataFrame and remove duplicate records."""

    cleaned_dataframe = clean_dataframe(dataframe)

    deduplicated_dataframe = remove_duplicates(cleaned_dataframe)

    return deduplicated_dataframe
