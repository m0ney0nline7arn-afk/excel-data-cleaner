import io
import json

import pandas as pd
import pytest
from openpyxl import load_workbook
from pandas.testing import assert_frame_equal

from src import store, table_io
from src.downloads import report_bytes, table_bytes
from src.engine import run_rules, validate_profile_rules
from src.presets import PRESETS
from src.quality import analyze, date_value


def test_csv_preserves_identifiers_and_header():
    data = "Отчёт\nкод;имя\n0012;Анна\n0003;Иван\n".encode("cp1251")
    df = table_io.read_table(data, "data.csv", header=2)
    assert df["код"].tolist() == ["0012", "0003"]


@pytest.mark.parametrize("data,name", [(b"", "a.csv"), (b"not excel", "a.xlsx"),
                                       (b"a,b\n1,2", "a.txt"), (b"a,a\n1,2", "a.csv")])
def test_invalid_uploads(data, name):
    with pytest.raises(ValueError):
        table_io.read_table(data, name)


def test_upload_limit(monkeypatch):
    monkeypatch.setattr(table_io, "MAX_BYTES", 3)
    with pytest.raises(ValueError):
        table_io.read_table(b"a\n123", "a.csv")


def test_excel_sheets_and_header():
    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        pd.DataFrame([["title", ""], ["code", "name"], ["001", "A"]]).to_excel(
            writer, sheet_name="Clients", header=False, index=False)
        pd.DataFrame({"x": [1]}).to_excel(writer, sheet_name="Other", index=False)
    data = buffer.getvalue()
    assert table_io.sheet_names(data, "a.xlsx") == ["Clients", "Other"]
    assert table_io.read_table(data, "a.xlsx", sheet="Clients", header=2).iloc[0]["code"] == "001"


def test_preview_is_non_mutating_and_reports_steps():
    source = pd.DataFrame({"id": ["001", "002", "002", None, None],
                           "name": ["  A  ", "B", "B", "C", "D"]})
    original = source.copy(deep=True)
    result, report = run_rules(source, [
        {"op": "text", "columns": ["name"], "action": "trim"},
        {"op": "drop_duplicates", "columns": ["id"], "keep": "first"}])
    assert_frame_equal(source, original)
    assert len(result) == 4
    assert report["duplicates_removed"] == 1
    assert report["changed_values"] == 1
    assert report["affected_rows"] == 2
    assert len(report["deleted_sample"]) == 1


@pytest.mark.parametrize("method,expected", [("value", "X"), ("mean", 2), ("median", 2),
                                             ("mode", 1), ("forward", 1), ("backward", 3)])
def test_missing_methods(method, expected):
    result, report = run_rules(pd.DataFrame({"n": [1, None, 3]}),
                               [{"op": "fill_missing", "columns": ["n"], "method": method, "value": "X"}])
    assert result.loc[1, "n"] == expected
    assert report["missing_filled"] == 1


def test_number_and_date_do_not_guess_or_erase_identifiers():
    df = pd.DataFrame({"n": ["1 234,50", "0012", "invalid", "12345678901234567"],
                       "d": ["03/04/2026", "2026-04-03", "31.02.2026", "04.03.2026"]})
    result, report = run_rules(df, [{"op": "number", "columns": ["n"], "decimal": ",", "thousands": " "},
                                    {"op": "date", "columns": ["d"], "order": "reject", "format": "iso"}])
    assert result["n"].tolist() == [1234.5, "0012", "invalid", "12345678901234567"]
    assert result["d"].tolist() == ["03/04/2026", "2026-04-03", "31.02.2026", "2026-03-04"]
    assert date_value("03/04/2026", "dmy").strftime("%Y-%m-%d") == "2026-04-03"
    assert date_value("03/04/2026", "mdy").strftime("%Y-%m-%d") == "2026-03-04"
    assert report["steps"][0]["issues"] and report["steps"][1]["issues"]


def test_phone_and_precision_are_preserved():
    df = pd.DataFrame({"phone": ["+1 (202) 555-0100", "123 ext 4"],
                       "amount": ["1.1234567890123456789", "12.50"]})
    result, _ = run_rules(df, [{"op": "phone", "columns": ["phone"]},
                                 {"op": "number", "columns": ["amount"], "decimal": ".", "thousands": ""}])
    assert result["phone"].tolist() == ["+12025550100", "123 ext 4"]
    assert result["amount"].tolist() == ["1.1234567890123456789", 12.5]
    with pytest.raises(ValueError):
        run_rules(df, [{"op": "type", "columns": ["amount"], "type": "number"}])


def test_column_operations_and_failures():
    df = pd.DataFrame({"full": ["A B", "C D"], "empty": [None, None]})
    result, report = run_rules(df, [
        {"op": "drop_empty_columns"}, {"op": "split", "columns": ["full"], "separator": " "},
        {"op": "join", "columns": ["full_1", "full_2"], "name": "name", "separator": "-"},
        {"op": "rename", "mapping": {"name": "label"}},
        {"op": "reorder", "columns": ["label", "full_2", "full_1"]}])
    assert result.columns.tolist() == ["label", "full_2", "full_1"]
    assert result["label"].tolist() == ["A-B", "C-D"]
    assert "empty" in report["removed_columns"]
    with pytest.raises(ValueError, match="отсутствующие"):
        run_rules(df, [{"op": "text", "columns": ["absent"], "action": "trim"}])
    with pytest.raises(ValueError):
        run_rules(df, [{"op": "rename", "mapping": {"full": "empty"}}])


def test_outliers_require_explicit_action():
    df = pd.DataFrame({"n": [1, 2, 3, 4, 100]})
    kept, _ = run_rules(df, [{"op": "outliers", "columns": ["n"], "action": "keep"}])
    clipped, _ = run_rules(df, [{"op": "outliers", "columns": ["n"], "action": "clip"}])
    dropped, _ = run_rules(df, [{"op": "outliers", "columns": ["n"], "action": "drop"}])
    assert len(kept) == 5 and clipped.iloc[-1, 0] < 100 and len(dropped) == 4


def test_quality_and_checks():
    df = pd.DataFrame({"email": ["bad", "a@example.com", ""], "age": [20, 25, 200]})
    q = analyze(df)
    assert q["missing"] == 1 and q["samples"] and q["score"] < 100
    _, report = run_rules(df, [{"op": "check", "columns": ["email"], "kind": "email"},
                               {"op": "check", "columns": ["email"], "kind": "required"}])
    assert all(s["issues"] for s in report["steps"])


def test_profiles_history_settings_are_local_and_do_not_store_samples(tmp_path):
    db = tmp_path / "db.sqlite3"
    rules = [{"op": "text", "columns": ["name"], "action": "trim"}]
    store.save_profile("Клиенты", "Описание", ["name"], rules, path=db)
    p = store.list_profiles(db)[0]
    assert p["rules"] == rules
    result, _ = run_rules(pd.DataFrame({"name": ["  Bob  "]}), p["rules"])
    assert result.loc[0, "name"] == "Bob"
    store.save_profile("Новый", "", ["name"], rules, p["id"], db)
    assert store.list_profiles(db)[0]["name"] == "Новый"
    assert store.schema_difference(["name"], ["other"]) == {"missing": ["name"], "extra": ["other"]}
    _, report = run_rules(pd.DataFrame({"name": [" Secret "]}), rules)
    store.add_history("clients.csv", report, path=db)
    assert "Secret" not in json.dumps(store.list_history(db), ensure_ascii=False)
    store.save_settings({"preview_rows": 30}, db)
    assert store.get_settings(db)["preview_rows"] == 30
    store.delete_profile(p["id"], db)
    store.clear_history(db)
    assert not store.list_profiles(db) and not store.list_history(db)


def test_downloads_and_report():
    df = pd.DataFrame({"id": ["001"], "text": ["=literal"]})
    xlsx = table_bytes(df, "xlsx")
    ws = load_workbook(io.BytesIO(xlsx)).active
    assert ws["A2"].value == "001" and ws["B2"].data_type == "s"
    assert ws.auto_filter.ref
    assert b"001" in table_bytes(df, "csv")
    _, report = run_rules(df, [])
    assert "changes_sample" not in json.loads(report_bytes(report))
    with pytest.raises(ValueError):
        table_bytes(df, "bad")


@pytest.mark.parametrize("preset", PRESETS.values())
def test_presets_have_valid_rules(preset):
    run_rules(pd.DataFrame(columns=preset["schema"]), preset["rules"])


def test_profile_validation_defers_data_dependent_columns():
    validate_profile_rules([{"op": "drop_empty_columns"},
                            {"op": "text", "columns": ["name"], "action": "trim"}], ["name", "unused"])
    with pytest.raises(ValueError):
        validate_profile_rules([{"op": "text", "columns": ["wrong"], "action": "trim"}], ["name"])
