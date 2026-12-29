"""Install dependencies and run tests in a temporary virtual environment."""

import os
import subprocess
import tempfile
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    with tempfile.TemporaryDirectory(prefix="excel-cleaner-check-") as tmp:
        env = Path(tmp) / "venv"
        venv.EnvBuilder(with_pip=True).create(env)
        python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
        for args in [
            ["-m", "pip", "install", "-q", "-r", "requirements.txt"],
            ["-m", "pytest", "-q"],
            ["-m", "compileall", "-q", "app.py", "src"],
        ]:
            subprocess.run([str(python), *args], cwd=ROOT, check=True)
    print("Проверка чистого окружения завершена.")


if __name__ == "__main__":
    main()
