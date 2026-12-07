
import logging

from src.config import LOG_FILE


def setup_logging():
    """Configure application logging."""

    LOG_FILE.parent.mkdir(
        parents=True,
        exist_ok=True
    )

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.FileHandler(
                LOG_FILE,
                encoding="utf-8"
            ),
            logging.StreamHandler(),
        ],
        force=True,
    )

    return logging.getLogger("excel_data_cleaner")
