
import pandas as pd
import pytest

from pathlib import Path
from src import loader


def test_find_input_files(monkeypatch, tmp_path):
    (tmp_path / "clients.csv").write_text("Name\nJohn", encoding="utf-8")
    (tmp_path / "report.xlsx").touch()
    (tmp_path / "notes.txt").touch()

    monkeypatch.setattr(loader, "INPUT_DIR", tmp_path)

    files = loader.find_input_files()

    file_names = {file.name for file in files}

    assert file_names == {"clients.csv", "report.xlsx"}


def test_load_csv(tmp_path):
    file_path = tmp_path / "clients.csv"

    pd.DataFrame({
        "Name": ["John", "Anna"],
        "City": ["Tashkent", "Samarkand"]
    }).to_csv(file_path, index=False)

    result = loader.load_file(file_path)

    assert len(result) == 2
    assert "Name" in result.columns
    assert result.iloc[0]["Name"] == "John"


def test_load_excel(tmp_path):
    file_path = tmp_path / "clients.xlsx"

    pd.DataFrame({
        "Name": ["David", "Sarah"],
        "City": ["Bukhara", "Andijan"]
    }).to_excel(file_path, index=False)

    result = loader.load_file(file_path)

    assert len(result) == 2
    assert result.iloc[0]["Name"] == "David"


def test_load_all_files(monkeypatch, tmp_path):
    pd.DataFrame({"Name": ["John"]}).to_csv(
        tmp_path / "first.csv", index=False
    )

    pd.DataFrame({"Name": ["Anna"]}).to_csv(
        tmp_path / "second.csv", index=False
    )

    monkeypatch.setattr(loader, "INPUT_DIR", tmp_path)

    result = loader.load_all_files()

    assert len(result) == 2
    assert "first.csv" in result
    assert "second.csv" in result


def test_no_supported_files(monkeypatch, tmp_path):
    monkeypatch.setattr(loader, "INPUT_DIR", tmp_path)

    with pytest.raises(FileNotFoundError):
        loader.load_all_files()


def test_unsupported_format(tmp_path):
    file_path = tmp_path / "data.txt"
    file_path.touch()

    with pytest.raises(ValueError):
        loader.load_file(file_path)


def test_load_csv_semicolon_cp1251(tmp_path):
    from src.loader import load_file

    file_path = tmp_path / "russian_customers.csv"

    file_path.write_text(
        "name;email;city\n"
        "Иван Иванов;ivan@example.com;Ташкент\n"
        "Пётр Петров;petr@example.com;Самарканд\n",
        encoding="cp1251",
    )

    dataframe = load_file(file_path)

    assert len(dataframe) == 2
    assert list(dataframe.columns) == [
        "name",
        "email",
        "city",
    ]

    assert dataframe.iloc[0]["name"] == "Иван Иванов"
    assert dataframe.iloc[0]["city"] == "Ташкент"


def test_load_csv_utf8_bom(tmp_path):
    from src.loader import load_file

    file_path = tmp_path / "customers_bom.csv"

    file_path.write_text(
        "name,email\n"
        "Alice,alice@example.com\n",
        encoding="utf-8-sig",
    )

    dataframe = load_file(file_path)

    assert len(dataframe) == 1
    assert "name" in dataframe.columns
    assert dataframe.iloc[0]["name"] == "Alice"


def test_load_empty_csv(tmp_path):
    from src.loader import load_file

    file_path = tmp_path / "empty.csv"

    # Создаём полностью пустой файл.
    file_path.write_text("", encoding="utf-8")

    with pytest.raises(
        ValueError,
        match="CSV file is empty",
    ):
        load_file(file_path)


def test_load_large_csv(tmp_path):
    import pandas as pd
    from src.loader import load_file

    file_path = tmp_path / "large.csv"

    rows = 50_000

    dataframe = pd.DataFrame({
        "name": [f"Customer {i}" for i in range(rows)],
        "email": [f"customer{i}@example.com" for i in range(rows)],
        "phone": [f"998901234{i:06d}" for i in range(rows)],
        "city": ["Tashkent"] * rows,
    })

    dataframe.to_csv(
        file_path,
        index=False,
        encoding="utf-8-sig",
    )

    result = load_file(file_path)

    assert len(result) == rows
    assert list(result.columns) == [
        "name",
        "email",
        "phone",
        "city",
    ]

    assert result.loc[0, "name"] == "Customer 0"
    assert result.loc[rows - 1, "name"] == f"Customer {rows - 1}"
