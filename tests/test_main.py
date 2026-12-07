
import pandas as pd
import pytest

import src.loader as loader_module
import src.exporter as exporter_module
import src.report as report_module
import src.logging_config as logging_module

from src.main import main


@pytest.fixture
def isolated_environment(tmp_path, monkeypatch):
    input_dir = tmp_path / "input"
    output_dir = tmp_path / "output"
    logs_dir = tmp_path / "logs"

    input_dir.mkdir()

    # Перенаправляем все операции в тестовые папки.
    monkeypatch.setattr(
        loader_module,
        "INPUT_DIR",
        input_dir,
    )

    monkeypatch.setattr(
        exporter_module,
        "OUTPUT_EXCEL",
        output_dir / "cleaned_data.xlsx",
    )

    monkeypatch.setattr(
        exporter_module,
        "OUTPUT_CSV",
        output_dir / "cleaned_data.csv",
    )

    monkeypatch.setattr(
        report_module,
        "OUTPUT_REPORT",
        output_dir / "cleaning_report.txt",
    )

    monkeypatch.setattr(
        logging_module,
        "LOG_FILE",
        logs_dir / "cleaner.log",
    )

    return {
        "input": input_dir,
        "output": output_dir,
        "logs": logs_dir,
    }


def test_main_success(isolated_environment):
    input_dir = isolated_environment["input"]
    output_dir = isolated_environment["output"]

    # Первый входной файл.
    file_1 = input_dir / "customers_1.csv"

    file_1.write_text(
        "name,email,phone\n"
        "Alice Smith,ALICE@example.com,+1 555 100 2000\n"
        "Bob Jones,,+1 555 200 3000\n",
        encoding="utf-8",
    )

    # Второй входной файл.
    file_2 = input_dir / "customers_2.csv"

    file_2.write_text(
        "name,email,city\n"
        "Alice Smith,alice@example.com,Tashkent\n"
        "Charlie Brown,,Samarkand\n",
        encoding="utf-8",
    )

    main()

    # Проверяем существование результатов.
    assert (output_dir / "cleaned_data.xlsx").exists()
    assert (output_dir / "cleaned_data.csv").exists()
    assert (output_dir / "cleaning_report.txt").exists()

    # Проверяем содержимое итогового CSV.
    result = pd.read_csv(
        output_dir / "cleaned_data.csv"
    )

    assert len(result) == 3

    # Дубликат Alice должен быть объединён.
    alice = result[
        result["email"] == "alice@example.com"
    ]

    assert len(alice) == 1
    assert alice.iloc[0]["city"] == "Tashkent"

    # Записи без email должны сохраниться.
    assert result["email"].isna().sum() == 2

    # Проверяем отчёт.
    report = (
        output_dir / "cleaning_report.txt"
    ).read_text(encoding="utf-8")

    assert "Files processed: 2" in report
    assert "Rows before cleaning: 4" in report
    assert "Rows after cleaning: 3" in report
    assert "Duplicates removed: 1" in report
    assert "Missing emails: 2" in report
    assert "STATUS: SUCCESS" in report


def test_main_empty_input(isolated_environment):
    logs_dir = isolated_environment["logs"]

    # Входная папка существует, но в ней нет файлов.
    with pytest.raises(FileNotFoundError):
        main()

    # Ошибка должна попасть в лог.
    log_file = logs_dir / "cleaner.log"

    assert log_file.exists()

    log_content = log_file.read_text(
        encoding="utf-8"
    )

    assert "Excel Data Cleaner failed" in log_content


def test_main_invalid_excel(isolated_environment):
    input_dir = isolated_environment["input"]
    logs_dir = isolated_environment["logs"]

    # Создаём файл с расширением XLSX,
    # но записываем в него обычный текст.
    invalid_file = input_dir / "broken.xlsx"

    invalid_file.write_text(
        "This is not a valid Excel file",
        encoding="utf-8",
    )

    with pytest.raises(Exception):
        main()

    # Проверяем, что ошибка записана в лог.
    log_file = logs_dir / "cleaner.log"

    assert log_file.exists()

    log_content = log_file.read_text(
        encoding="utf-8"
    )

    assert "Excel Data Cleaner failed" in log_content


def test_main_repeat_run(isolated_environment):
    input_dir = isolated_environment["input"]
    output_dir = isolated_environment["output"]
    logs_dir = isolated_environment["logs"]

    input_file = input_dir / "customers.csv"

    input_file.write_text(
        "name,email\n"
        "Alice,alice@example.com\n"
        "Bob,bob@example.com\n",
        encoding="utf-8",
    )

    # Первый запуск.
    main()

    first_result = pd.read_csv(
        output_dir / "cleaned_data.csv"
    )

    # Второй запуск.
    main()

    second_result = pd.read_csv(
        output_dir / "cleaned_data.csv"
    )

    # Количество записей должно остаться одинаковым.
    assert len(first_result) == 2
    assert len(second_result) == 2

    # Файлы должны существовать после повторного запуска.
    assert (output_dir / "cleaned_data.xlsx").exists()
    assert (output_dir / "cleaning_report.txt").exists()

    # Проверяем, что оба запуска записались в лог.
    log_content = (
        logs_dir / "cleaner.log"
    ).read_text(encoding="utf-8")

    assert log_content.count(
        "Starting Excel Data Cleaner"
    ) == 2


def test_main_missing_name(isolated_environment):
    input_dir = isolated_environment["input"]
    output_dir = isolated_environment["output"]
    logs_dir = isolated_environment["logs"]

    file_path = input_dir / "customers.csv"

    # Данные есть, но обязательного столбца name нет.
    file_path.write_text(
        "email,phone,city\n"
        "alice@example.com,998901234567,Tashkent\n"
        "bob@example.com,998907654321,Samarkand\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError):
        main()

    # Проверяем запись ошибки в лог.
    log_file = logs_dir / "cleaner.log"

    assert log_file.exists()

    log_content = log_file.read_text(
        encoding="utf-8"
    )

    assert "Excel Data Cleaner failed" in log_content
    assert "name" in log_content.lower()

    # Экспорт не должен происходить.
    assert not (output_dir / "cleaned_data.csv").exists()
    assert not (output_dir / "cleaned_data.xlsx").exists()
