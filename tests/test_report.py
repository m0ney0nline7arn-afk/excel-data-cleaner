
import pandas as pd

from src.report import (
    count_missing_values,
    generate_report,
)


def test_count_missing_values():
    dataframe = pd.DataFrame({
        "email": [
            "john@gmail.com",
            None,
            "anna@gmail.com",
            None,
        ]
    })

    assert count_missing_values(dataframe, "email") == 2


def test_count_missing_values_missing_column():
    dataframe = pd.DataFrame({
        "name": ["John", "Anna"]
    })

    assert count_missing_values(dataframe, "email") == 0


def test_generate_report(tmp_path):
    dataframe = pd.DataFrame({
        "name": ["John", "Anna"],
        "email": ["john@gmail.com", None],
        "phone": ["998901112233", None],
    })

    output_files = {
        "excel": "output/cleaned_data.xlsx",
        "csv": "output/cleaned_data.csv",
    }

    report_path = tmp_path / "cleaning_report.txt"

    result = generate_report(
        files_processed=2,
        rows_before=3,
        final_dataframe=dataframe,
        output_files=output_files,
        output_path=report_path,
    )

    assert result.exists()

    report = result.read_text(encoding="utf-8")

    assert "Files processed: 2" in report
    assert "Rows before cleaning: 3" in report
    assert "Rows after cleaning: 2" in report
    assert "Duplicates removed: 1" in report
    assert "Missing emails: 1" in report
    assert "Missing phone numbers: 1" in report
    assert "STATUS: SUCCESS" in report
