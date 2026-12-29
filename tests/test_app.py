import pandas as pd
from pathlib import Path
from streamlit.testing.v1 import AppTest

from src import store


def test_local_workflow(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "app.sqlite3")
    app = AppTest.from_file(Path(__file__).resolve().parent.parent / "app.py", default_timeout=20).run()
    assert not app.exception
    for page in ["Загрузка", "Профили", "История", "Настройки"]:
        app.radio(key="page").set_value(page).run()
        assert not app.exception
    app.session_state["source"] = pd.DataFrame({"name": ["  Alice  ", "Bob"]})
    app.session_state["filename"] = "test.csv"
    app.session_state["file_id"] = "test"
    app.radio(key="page").set_value("Очистка").run()
    app.multiselect[0].set_value(["name"]).run()
    next(b for b in app.button if b.label == "Проверить правило").click().run()
    assert not app.exception
    next(b for b in app.button if b.label == "Добавить проверенное правило").click().run()
    assert len(app.session_state["rules"]) == 1
    app.radio(key="page").set_value("Предпросмотр").run()
    next(b for b in app.button if b.label == "Подтвердить результат").click().run()
    assert not app.exception
    assert len(store.list_history()) == 1
    assert app.session_state["page"] == "Экспорт"
