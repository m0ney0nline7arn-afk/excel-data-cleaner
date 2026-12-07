
import pandas as pd

from src.exporter import (
    export_to_excel,
    export_to_csv,
    export_data,
)


def test_export_to_excel(tmp_path):
    dataframe = pd.DataFrame({
        "name": ["John", "Anna"],
        "email": ["john@gmail.com", "anna@gmail.com"],
    })

    output_path = tmp_path / "result.xlsx"

    result = export_to_excel(dataframe, output_path)

    assert result.exists()

    loaded_dataframe = pd.read_excel(result)

    assert len(loaded_dataframe) == 2
    assert loaded_dataframe.iloc[0]["name"] == "John"


def test_export_to_csv(tmp_path):
    dataframe = pd.DataFrame({
        "name": ["John", "Anna"],
        "email": ["john@gmail.com", "anna@gmail.com"],
    })

    output_path = tmp_path / "result.csv"

    result = export_to_csv(dataframe, output_path)

    assert result.exists()

    loaded_dataframe = pd.read_csv(result)

    assert len(loaded_dataframe) == 2
    assert loaded_dataframe.iloc[0]["name"] == "John"


def test_export_data(tmp_path, monkeypatch):
    import src.exporter as exporter

    monkeypatch.setattr(
        exporter,
        "OUTPUT_EXCEL",
        tmp_path / "output" / "result.xlsx"
    )

    monkeypatch.setattr(
        exporter,
        "OUTPUT_CSV",
        tmp_path / "output" / "result.csv"
    )

    dataframe = pd.DataFrame({
        "name": ["John"],
        "email": ["john@gmail.com"],
    })

    result = exporter.export_data(dataframe)

    assert result["excel"].exists()
    assert result["csv"].exists()
