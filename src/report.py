
from pathlib import Path
import pandas as pd

from src.config import OUTPUT_REPORT


def count_missing_values(
    dataframe: pd.DataFrame,
    column: str,
) -> int:
    if column not in dataframe.columns:
        return 0

    return int(dataframe[column].isna().sum())


def generate_report(
    files_processed: int,
    rows_before: int,
    final_dataframe: pd.DataFrame,
    output_files: dict,
    output_path: Path | None = None,
) -> Path:
    if output_path is None:
        output_path = OUTPUT_REPORT

    rows_after = len(final_dataframe)
    duplicates_removed = rows_before - rows_after

    missing_emails = count_missing_values(
        final_dataframe,
        "email",
    )

    missing_phones = count_missing_values(
        final_dataframe,
        "phone",
    )

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    report_content = f"""
EXCEL DATA CLEANER REPORT
========================================

PROCESSING SUMMARY

Files processed: {files_processed}
Rows before cleaning: {rows_before}
Rows after cleaning: {rows_after}

DATA QUALITY

Duplicates removed: {duplicates_removed}
Missing emails: {missing_emails}
Missing phone numbers: {missing_phones}

OUTPUT FILES

Excel: {output_files["excel"]}
CSV: {output_files["csv"]}

STATUS: SUCCESS
"""

    output_path.write_text(
        report_content.strip() + "\n",
        encoding="utf-8",
    )

    return output_path
