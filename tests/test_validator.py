
import pandas as pd
import pytest

from src.validator import (
    normalize_column_name,
    normalize_columns,
    validate_dataframe,
    validate_all_data,
)


def test_normalize_column_name():
    assert normalize_column_name(" Name ") == "name"
    assert normalize_column_name("Full Name") == "name"
    assert normalize_column_name("E-mail") == "email"
    assert normalize_column_name("Phone Number") == "phone"
    assert normalize_column_name("Customer City") == "customer_city"


def test_normalize_columns():
    dataframe = pd.DataFrame({
        "Full Name": ["John"],
        "E-mail": ["john@gmail.com"],
        "Phone Number": ["998901112233"],
    })

    result = normalize_columns(dataframe)

    assert list(result.columns) == ["name", "email", "phone"]


def test_normalize_columns_duplicate():
    dataframe = pd.DataFrame({
        "Name": ["John"],
        "Full Name": ["John Smith"],
    })

    with pytest.raises(ValueError, match="Duplicate columns"):
        normalize_columns(dataframe)


def test_validate_dataframe_success():
    dataframe = pd.DataFrame({
        "Name": ["John"],
        "Email": ["john@gmail.com"],
    })

    result = validate_dataframe(dataframe)

    assert "name" in result.columns
    assert "email" in result.columns


def test_validate_dataframe_without_email():
    dataframe = pd.DataFrame({
        "Name": ["John"],
        "City": ["Tashkent"],
    })

    result = validate_dataframe(dataframe)

    assert "name" in result.columns
    assert "email" not in result.columns


def test_validate_dataframe_missing_name():
    dataframe = pd.DataFrame({
        "Email": ["john@gmail.com"],
        "City": ["Tashkent"],
    })

    with pytest.raises(ValueError, match="Missing required columns"):
        validate_dataframe(dataframe)


def test_validate_all_data():
    data = {
        "first.csv": pd.DataFrame({
            "Name": ["John"],
        }),
        "second.csv": pd.DataFrame({
            "Full Name": ["Anna"],
        }),
    }

    result = validate_all_data(data)

    assert len(result) == 2
    assert list(result["first.csv"].columns) == ["name"]
    assert list(result["second.csv"].columns) == ["name"]


def test_validate_all_data_error():
    data = {
        "bad.csv": pd.DataFrame({
            "Email": ["john@gmail.com"],
        }),
    }

    with pytest.raises(ValueError, match="bad.csv"):
        validate_all_data(data)


def test_normalize_unknown_columns():
    import pandas as pd
    from src.validator import normalize_columns

    dataframe = pd.DataFrame({
        "Name": ["Alice"],
        "Company Name": ["Google"],
        "Registration Date": ["2026-12-01"],
        "Customer Type": ["VIP"],
    })

    result = normalize_columns(dataframe)

    assert list(result.columns) == [
        "name",
        "company_name",
        "registration_date",
        "customer_type",
    ]

    assert result.loc[0, "company_name"] == "Google"
    assert result.loc[0, "customer_type"] == "VIP"
