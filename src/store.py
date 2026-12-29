"""Local SQLite storage for profiles, settings and operation metadata."""

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from src.config import BASE_DIR

DEFAULTS = {"date_format": "iso", "csv_separator": "auto", "csv_encoding": "auto",
            "preview_rows": 100, "missing_method": "value", "max_file_mb": 25}
DB_PATH = Path(os.environ.get("EXCEL_CLEANER_DB", BASE_DIR / "data" / "database" / "cleaner.sqlite3"))


@contextmanager
def connect(path: Path | None = None):
    """Open a transaction and close the connection after use."""
    path = Path(path or DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    try:
        con.executescript("""
            CREATE TABLE IF NOT EXISTS profiles (
                id INTEGER PRIMARY KEY, name TEXT NOT NULL UNIQUE,
                description TEXT NOT NULL, schema_json TEXT NOT NULL, rules_json TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS history (
                id INTEGER PRIMARY KEY, created TEXT NOT NULL, filename TEXT NOT NULL,
                metadata_json TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS settings (key TEXT PRIMARY KEY, value TEXT NOT NULL);
        """)
        with con:
            yield con
    finally:
        con.close()


def save_profile(name: str, description: str, schema: list[str], rules: list[dict],
                 profile_id: int | None = None, path: Path | None = None) -> None:
    if not name.strip():
        raise ValueError("Укажите название профиля.")
    values = (name.strip(), description, json.dumps(schema, ensure_ascii=False),
              json.dumps(rules, ensure_ascii=False))
    try:
        with connect(path) as con:
            if profile_id is None:
                con.execute("INSERT INTO profiles(name,description,schema_json,rules_json) VALUES(?,?,?,?)", values)
            else:
                cursor = con.execute("UPDATE profiles SET name=?,description=?,schema_json=?,rules_json=? WHERE id=?",
                                     (*values, profile_id))
                if not cursor.rowcount:
                    raise ValueError("Профиль не найден.")
    except sqlite3.IntegrityError as exc:
        raise ValueError("Профиль с таким названием уже существует.") from exc


def list_profiles(path: Path | None = None) -> list[dict]:
    with connect(path) as con:
        rows = con.execute("SELECT * FROM profiles ORDER BY name").fetchall()
    return [{"id": r["id"], "name": r["name"], "description": r["description"],
             "schema": json.loads(r["schema_json"]), "rules": json.loads(r["rules_json"])} for r in rows]


def delete_profile(profile_id: int, path: Path | None = None) -> None:
    with connect(path) as con:
        con.execute("DELETE FROM profiles WHERE id=?", (profile_id,))


def schema_difference(expected: list[str], actual: list[str]) -> dict:
    """Compare names exactly, independent of column order."""
    return {"missing": sorted(set(expected) - set(actual)), "extra": sorted(set(actual) - set(expected))}


def add_history(filename: str, report: dict, status: str = "success", error: str = "",
                path: Path | None = None) -> None:
    # Store only operation metadata. Preview samples can contain personal data.
    keys = ("rows_before", "columns_before", "rows_after", "columns_after", "duplicates_removed",
            "missing_filled", "changed_values")
    metadata = {key: report.get(key, 0) for key in keys}
    metadata.update({"problems": report.get("problems", 0), "status": status, "error": error,
                     "rules": [step["rule"] for step in report.get("steps", [])]})
    with connect(path) as con:
        con.execute("INSERT INTO history(created,filename,metadata_json) VALUES(?,?,?)",
                    (datetime.now(timezone.utc).isoformat(timespec="seconds"), Path(filename).name,
                     json.dumps(metadata, ensure_ascii=False)))


def list_history(path: Path | None = None) -> list[dict]:
    with connect(path) as con:
        rows = con.execute("SELECT * FROM history ORDER BY id DESC").fetchall()
    return [{"id": r["id"], "created": r["created"], "filename": r["filename"],
             **json.loads(r["metadata_json"])} for r in rows]


def clear_history(path: Path | None = None) -> None:
    with connect(path) as con:
        con.execute("DELETE FROM history")


def get_settings(path: Path | None = None) -> dict:
    with connect(path) as con:
        rows = con.execute("SELECT key,value FROM settings").fetchall()
    return {**DEFAULTS, **{r["key"]: json.loads(r["value"]) for r in rows if r["key"] in DEFAULTS}}


def save_settings(settings: dict, path: Path | None = None) -> None:
    with connect(path) as con:
        con.executemany("INSERT OR REPLACE INTO settings(key,value) VALUES(?,?)",
                        [(k, json.dumps(v)) for k, v in settings.items() if k in DEFAULTS])
