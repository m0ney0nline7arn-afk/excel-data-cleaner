
import pandas as pd
import pytest

from src.merger import merge_dataframes


def test_merge_two_dataframes():
    data = {
        "first.csv": pd.DataFrame({
            "name": ["John", "Anna"],
            "email": ["john@gmail.com", "anna@gmail.com"],
        }),
        "second.csv": pd.DataFrame({
            "name": ["Michael"],
            "email": ["michael@gmail.com"],
        }),
    }

    result = merge_dataframes(data)

    assert len(result) == 3
    assert list(result.columns) == ["name", "email"]


def test_merge_preserves_all_rows():
    data = {
        "first.csv": pd.DataFrame({
            "name": ["John", "Anna"],
        }),
        "second.csv": pd.DataFrame({
            "name": ["Michael", "Sarah"],
        }),
    }

    result = merge_dataframes(data)

    assert result["name"].tolist() == [
        "John", "Anna", "Michael", "Sarah"
    ]


def test_merge_different_columns():
    data = {
        "first.csv": pd.DataFrame({
            "name": ["John"],
            "email": ["john@gmail.com"],
        }),
        "second.csv": pd.DataFrame({
            "name": ["Anna"],
            "city": ["Tashkent"],
        }),
    }

    result = merge_dataframes(data)

    assert set(result.columns) == {"name", "email", "city"}
    assert pd.isna(result.iloc[0]["city"])
    assert pd.isna(result.iloc[1]["email"])


def test_merge_empty_data():
    with pytest.raises(ValueError, match="No DataFrames"):
        merge_dataframes({})


def test_merge_invalid_dataframe():
    data = {
        "first.csv": "invalid data"
    }

    with pytest.raises(TypeError, match="first.csv"):
        merge_dataframes(data)


def test_merge_preserves_missing_emails():
    data = {
        "first.csv": pd.DataFrame({
            "name": ["John"],
            "email": [None],
        }),
        "second.csv": pd.DataFrame({
            "name": ["Anna"],
            "email": ["anna@gmail.com"],
        }),
    }

    result = merge_dataframes(data)

    assert len(result) == 2
    assert pd.isna(result.iloc[0]["email"])
    assert result.iloc[1]["email"] == "anna@gmail.com"
