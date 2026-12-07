# Excel Data Cleaner

A Python-based data cleaning tool that processes multiple CSV and Excel files, normalizes customer information, removes duplicate records, merges datasets, and exports clean data to CSV and Excel.

## Overview

Businesses often receive customer data from different sources in inconsistent formats. Spreadsheets may contain duplicate records, inconsistent column names, extra whitespace, missing values, and incorrectly formatted phone numbers.

This project automates the data cleaning process.

The application loads multiple CSV and XLSX files, validates their structure, normalizes customer information, merges the datasets, removes duplicate records, and generates clean output files with a processing report.

Original input files are never modified.

## Features

- Multiple CSV and XLSX file processing
- Automatic input file detection
- Support for different CSV encodings
- Automatic CSV delimiter detection
- Column name normalization
- Common column alias recognition
- Required field validation
- Whitespace normalization
- Email normalization
- Phone number normalization
- Missing-value handling
- Additional column preservation
- Unknown column name normalization to snake_case
- CRM summary row removal
- Multiple dataset merging
- Duplicate removal based on non-empty email addresses
- Preservation of records without email addresses
- Conflict resolution by retaining the first non-empty value
- CSV and Excel export
- Processing statistics and data quality report
- Logging to file and console
- Automated tests with Pytest

## Technology Stack

| Technology | Purpose                              |
| ---------- | ------------------------------------ |
| Python     | Main programming language            |
| Pandas     | Data processing and manipulation     |
| OpenPyXL   | Excel file processing and formatting |
| CSV        | Data import and export               |
| Logging    | Execution monitoring                 |
| Pytest     | Automated testing                    |

## Project Structure

```text
03_excel_data_cleaner/
├── input/
│   └── sample_files/
├── output/
│   ├── cleaned_data.csv
│   ├── cleaned_data.xlsx
│   └── cleaning_report.txt
├── logs/
│   └── cleaner.log
├── src/
│   ├── __init__.py
│   ├── config.py
│   ├── loader.py
│   ├── validator.py
│   ├── cleaner.py
│   ├── merger.py
│   ├── exporter.py
│   ├── report.py
│   ├── logging_config.py
│   └── main.py
├── tests/
│   ├── __init__.py
│   ├── test_loader.py
│   ├── test_validator.py
│   ├── test_cleaner.py
│   ├── test_merger.py
│   ├── test_exporter.py
│   ├── test_report.py
│   └── test_main.py
├── .gitignore
├── requirements.txt
└── README.md
```

## Installation

Clone the repository:

```bash
git clone https://github.com/m0ney0nline7arn-afk/excel-data-cleaner.git
cd excel-data-cleaner
```

Create a virtual environment:

```bash
python -m venv .venv
```

Activate it on Windows:

```powershell
.\.venv\Scripts\Activate.ps1
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## Input Data

Place CSV or XLSX files inside the `input/` directory.

The application recognizes common variations of column names and normalizes them.

### Required column

- `name`

### Optional columns

- `email`
- `phone`
- `city`

Additional columns are preserved and normalized.

The application does not remove records simply because their email address is missing.

## Data Cleaning Rules

| Field              | Processing                                            |
| ------------------ | ----------------------------------------------------- |
| Name               | Removes leading, trailing, and excessive whitespace   |
| Email              | Trims whitespace and converts to lowercase            |
| Phone              | Removes non-digit characters                          |
| Column names       | Normalizes names and recognizes common aliases        |
| Duplicate records  | Removes duplicates based on non-empty email addresses |
| Missing email      | Preserves records without email addresses             |
| Additional columns | Preserves available data                              |
| Summary rows       | Removes recognized CRM summary rows                   |

When duplicate records contain conflicting values, the application retains the first non-empty value.

## Usage

Run the application:

```bash
python -m src.main
```

The program will:

1. Find CSV and XLSX files in the input directory.
2. Load the available datasets.
3. Validate the data structure.
4. Normalize column names.
5. Clean individual datasets.
6. Remove recognized summary rows.
7. Merge the datasets.
8. Remove duplicate records based on email.
9. Export the cleaned data to CSV and Excel.
10. Generate a processing report.
11. Write execution logs.

## Output

Generated files:

- `output/cleaned_data.csv`
- `output/cleaned_data.xlsx`
- `output/cleaning_report.txt`
- `logs/cleaner.log`

## Example Statistics

Example results from the included sample dataset:

| Metric                  | Result |
| ----------------------- | -----: |
| Files processed         |      2 |
| Rows before cleaning    |     22 |
| Rows after cleaning     |     16 |
| Duplicates removed      |      6 |
| Missing email addresses |      6 |
| Missing phone numbers   |      0 |

## Testing

Run automated tests:

```bash
pytest -v
```

The test suite covers file loading, CSV encodings, column validation, data cleaning, phone and email normalization, duplicate removal, dataset merging, file exports, report generation, and application-level integration.

**Latest test result: 52 passed.**

## License

This project is licensed under the MIT License. See the [License](License) file for details.
