
from pathlib import Path


# Project directories
BASE_DIR = Path(__file__).resolve().parent.parent

INPUT_DIR = BASE_DIR / "input"
OUTPUT_DIR = BASE_DIR / "output"
LOGS_DIR = BASE_DIR / "logs"
LOG_FILE = LOGS_DIR / "cleaner.log"


# Supported file formats
SUPPORTED_FORMATS = {".csv", ".xlsx"}


# Output filenames
OUTPUT_EXCEL = OUTPUT_DIR / "cleaned_data.xlsx"
OUTPUT_CSV = OUTPUT_DIR / "cleaned_data.csv"
OUTPUT_REPORT = OUTPUT_DIR / "cleaning_report.txt"


# Required columns
REQUIRED_COLUMNS = {"name"}


# Column name normalization
COLUMN_ALIASES = {
    "name": "name",
    "full name": "name",
    "customer name": "name",
    "client name": "name",

    "email": "email",
    "e mail": "email",
    "email address": "email",

    "phone": "phone",
    "telephone": "phone",
    "phone number": "phone",

    "city": "city",
    "location": "city",
}
