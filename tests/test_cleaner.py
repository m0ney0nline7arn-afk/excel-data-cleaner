
import pandas as pd
from src.cleaner import clean_merged_data
from pandas.testing import assert_frame_equal

from src.cleaner import (
    clean_text,
    normalize_email,
    normalize_phone,
    clean_dataframe,
    remove_duplicates,
    clean_all_data,
)


def test_clean_text():
    assert clean_text("  John    Smith  ") == "John Smith"


def test_clean_text_empty():
    result = clean_text("   ")

    assert pd.isna(result)


def test_normalize_email():
    assert normalize_email(" JOHN@GMAIL.COM ") == "john@gmail.com"


def test_normalize_email_empty():
    result = normalize_email("   ")

    assert pd.isna(result)


def test_normalize_phone():
    assert normalize_phone("+998 (90) 111-22-33") == "998901112233"


def test_normalize_phone_empty():
    result = normalize_phone("   ")

    assert pd.isna(result)


def test_clean_dataframe():
    dataframe = pd.DataFrame({
        "name": ["  John    Smith  ", " Anna Brown "],
        "email": [" JOHN@GMAIL.COM ", " ANNA@GMAIL.COM "],
        "phone": ["+998 (90) 111-22-33", "998 90 111 22 44"],
    })

    result = clean_dataframe(dataframe)

    assert result.iloc[0]["name"] == "John Smith"
    assert result.iloc[0]["email"] == "john@gmail.com"
    assert result.iloc[0]["phone"] == "998901112233"

    # Original DataFrame must remain unchanged.
    assert dataframe.iloc[0]["name"] == "  John    Smith  "


def test_remove_duplicates():
    dataframe = pd.DataFrame({
        "name": ["John Smith", "John Smith", "Anna Brown"],
        "email": [
            "john@gmail.com",
            "john@gmail.com",
            "anna@gmail.com",
        ],
        "phone": [pd.NA, "998901112233", "998901112244"],
    })

    result = remove_duplicates(dataframe)

    assert len(result) == 2
    assert result.iloc[0]["phone"] == "998901112233"


def test_remove_duplicates_preserves_missing_emails():
    dataframe = pd.DataFrame({
        "name": ["David Wilson", "David Wilson"],
        "email": [pd.NA, pd.NA],
        "phone": ["998901112255", "998901112266"],
    })

    result = remove_duplicates(dataframe)

    assert len(result) == 2


def test_remove_duplicates_keeps_first_conflicting_value():
    dataframe = pd.DataFrame({
        "name": ["John Smith", "John Smith"],
        "email": ["john@gmail.com", "john@gmail.com"],
        "phone": ["111", "222"],
    })

    result = remove_duplicates(dataframe)

    assert len(result) == 1
    assert result.iloc[0]["phone"] == "111"


def test_clean_all_data():
    data = {
        "clients.csv": pd.DataFrame({
            "name": ["  John Smith  "],
            "email": [" JOHN@GMAIL.COM "],
        }),
    }

    result = clean_all_data(data)

    assert "clients.csv" in result
    assert result["clients.csv"].iloc[0]["name"] == "John Smith"
    assert result["clients.csv"].iloc[0]["email"] == "john@gmail.com"


def test_clean_merged_data_removes_duplicates():
    dataframe = pd.DataFrame({
        "name": ["John Smith", " John Smith "],
        "email": ["JOHN@gmail.com", "john@gmail.com"],
        "phone": ["998 90 111 22 33", "998901112233"],
    })

    result = clean_merged_data(dataframe)

    assert len(result) == 1
    assert result.iloc[0]["email"] == "john@gmail.com"
    assert result.iloc[0]["phone"] == "998901112233"


def test_clean_dataframe_preserves_extra_columns():
    import pandas as pd
    from src.cleaner import clean_dataframe

    dataframe = pd.DataFrame({
        "name": [" Alice "],
        "email": ["ALICE@EXAMPLE.COM"],
        "company_name": [" Google "],
        "age": [25],
    })

    result = clean_dataframe(dataframe)

    assert list(result.columns) == [
        "name",
        "email",
        "company_name",
        "age",
    ]

    assert result.loc[0, "name"] == "Alice"
    assert result.loc[0, "email"] == "alice@example.com"
    assert result.loc[0, "company_name"] == "Google"
    assert result.loc[0, "age"] == 25

def test_normalize_phone_float_value():
    assert normalize_phone(15552345678.0) == "15552345678"


def test_remove_summary_rows():
    import pandas as pd
    from src.cleaner import remove_summary_rows

    dataframe = pd.DataFrame({
        "name": ["John", "Итого записей:"],
        "email": ["john@example.com", None],
        "deal_stage": ["New", "Общий бюджет:"],
    })

    result = remove_summary_rows(dataframe)

    assert len(result) == 1
    assert result.iloc[0]["name"] == "John"


def test_clean_dataframe_preserves_rows_without_email():
    import pandas as pd
    from src.cleaner import clean_dataframe

    dataframe = pd.DataFrame({
        "name": ["John", "Jane"],
        "email": ["john@example.com", None],
        "phone": ["15552345678.0", None],
    })

    result = clean_dataframe(dataframe)

    assert len(result) == 2
    assert pd.isna(result.iloc[1]["email"])
    assert result.iloc[0]["phone"] == "15552345678"