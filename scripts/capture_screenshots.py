"""Capture real local UI screenshots with Playwright and an installed browser."""

import argparse
import os
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent


def capture(browser_path: str | None) -> None:
    output = ROOT / "docs" / "screenshots"
    output.mkdir(parents=True, exist_ok=True)
    demo = ROOT / "data" / "demo" / "messy_customers.xlsx"
    if not demo.exists():
        raise SystemExit("Сначала запустите генератор демо-данных.")
    with tempfile.TemporaryDirectory() as tmp:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1", 0))
            port = sock.getsockname()[1]
        env = {**os.environ, "EXCEL_CLEANER_DB": str(Path(tmp) / "test.sqlite3")}
        flags = subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0
        server = subprocess.Popen(
            [sys.executable, "-m", "streamlit", "run", "app.py", "--server.headless=true",
             "--server.address=127.0.0.1", f"--server.port={port}"],
            cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=flags)
        try:
            url = f"http://127.0.0.1:{port}"
            for _ in range(100):
                try:
                    urllib.request.urlopen(url + "/_stcore/health", timeout=1).close()
                    break
                except OSError:
                    if server.poll() is not None:
                        raise RuntimeError("Streamlit завершился до запуска.")
                    time.sleep(0.3)
            with sync_playwright() as pw:
                browser = pw.chromium.launch(executable_path=browser_path, headless=True)
                page = browser.new_page(viewport={"width": 1440, "height": 1000}, device_scale_factor=1)
                page.goto(url)
                page.get_by_role("heading", name="Excel Data Cleaner").wait_for()
                sidebar = page.get_by_test_id("stSidebar")
                def navigate(name):
                    sidebar.get_by_text(name, exact=True).click()
                def shot(filename, ready):
                    ready.wait_for()
                    page.wait_for_timeout(1400)
                    page.get_by_test_id("stMain").evaluate("(el) => { el.scrollTop = 0; }")
                    page.screenshot(path=str(output / filename))
                navigate("Загрузка")
                page.locator('input[type="file"]').set_input_files(str(demo))
                page.get_by_role("button", name="Прочитать и открыть").click()
                page.get_by_role("heading", name="Анализ данных").wait_for()
                shot("analysis.png", page.get_by_text("По столбцам", exact=True))
                navigate("Очистка")
                page.get_by_role("heading", name="Настройка очистки").wait_for()
                shot("cleaning.png", page.get_by_text("Добавить правило", exact=True))
                navigate("Профили")
                page.get_by_text("Готовые сценарии", exact=True).click()
                page.get_by_text("Клиентская база", exact=True).click()
                shot("profiles.png", page.get_by_text("Минимальные обязательные столбцы", exact=False).first)
                page.get_by_text("Использовать профиль с дополнительными столбцами", exact=True).first.click()
                page.get_by_role("button", name="Применить профиль").first.click()
                page.get_by_role("heading", name="Предварительный просмотр").wait_for()
                shot("preview.png", page.get_by_role("button", name="Подтвердить результат"))
                page.get_by_role("button", name="Подтвердить результат").click()
                page.get_by_role("heading", name="Экспорт результата").wait_for()
                page.get_by_role("button", name="Подготовить файл").click()
                page.get_by_role("button", name="Скачать таблицу").wait_for()
                navigate("История")
                page.get_by_role("heading", name="История операций").wait_for()
                navigate("Главная")
                shot("dashboard.png", page.get_by_text("Активность обработки", exact=True))
                browser.close()
        finally:
            server.terminate()
            server.wait(timeout=15)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--browser", default=os.environ.get("BROWSER_EXECUTABLE"),
                        help="Путь к Chromium или совместимому браузеру")
    capture(parser.parse_args().browser)
