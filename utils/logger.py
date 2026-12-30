import logging

ROOT_LOGGER_NAME = "qwqer"


def get_logger(name: str) -> logging.Logger:
    """Return a framework logger. Everything logged under 'qwqer.*' also becomes a step in the PDF report.
    Console output format/level is configured in pytest.ini (log_cli)."""
    logger = logging.getLogger(f"{ROOT_LOGGER_NAME}.{name}")
    logging.getLogger(ROOT_LOGGER_NAME).setLevel(logging.INFO)
    return logger
