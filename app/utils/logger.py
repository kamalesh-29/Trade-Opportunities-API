"""
Logging configuration for Trade Opportunities API.

Provides structured, rotating file logs alongside console output.
"""

import logging
import os
import sys
from logging.handlers import RotatingFileHandler


def setup_logging(log_level: str = "INFO") -> logging.Logger:
    """
    Configure and return the application-wide logger.

    Args:
        log_level: Logging verbosity (DEBUG, INFO, WARNING, ERROR, CRITICAL).

    Returns:
        Configured root logger instance.
    """
    numeric_level = getattr(logging, log_level.upper(), logging.INFO)

    # Create logs directory if it doesn't exist
    log_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "logs")
    os.makedirs(log_dir, exist_ok=True)

    log_file = os.path.join(log_dir, "app.log")

    # Formatter
    formatter = logging.Formatter(
        fmt="%(asctime)s | %(name)-25s | %(levelname)-8s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(numeric_level)
    console_handler.setFormatter(formatter)

    # Rotating file handler — 10 MB per file, keep 3 backups
    file_handler = RotatingFileHandler(
        log_file, maxBytes=10_000_000, backupCount=3, encoding="utf-8"
    )
    file_handler.setLevel(numeric_level)
    file_handler.setFormatter(formatter)

    # Root logger
    root_logger = logging.getLogger("trade_api")
    root_logger.setLevel(numeric_level)
    root_logger.handlers.clear()
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)

    return root_logger


def get_logger(name: str) -> logging.Logger:
    """
    Get a child logger under the application namespace.

    Args:
        name: Logger name (typically __name__ of the calling module).

    Returns:
        A child logger instance.
    """
    return logging.getLogger(f"trade_api.{name}")
