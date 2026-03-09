"""
logger.py - Logging System
Provides a centralized logging setup with rotating file handlers and console output.
All modules should use get_logger() to obtain their named logger.
"""

import logging
import sys
from pathlib import Path
from logging.handlers import RotatingFileHandler
from datetime import datetime


class Logger:
    """Centralized logging manager with file rotation and console output."""

    _initialized = False
    _log_dir = None

    @classmethod
    def setup(cls, log_dir: str = "logs", level: int = logging.DEBUG):
        """
        Initialize the logging system. Call once at application start.
        
        Args:
            log_dir: Directory to store log files.
            level: Logging level (default: DEBUG).
        """
        if cls._initialized:
            return

        cls._log_dir = Path(log_dir)
        cls._log_dir.mkdir(parents=True, exist_ok=True)

        # Create a log file with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        log_file = cls._log_dir / f"automation_{timestamp}.log"

        # Root logger configuration
        root_logger = logging.getLogger()
        root_logger.setLevel(level)

        # Formatter
        formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)-25s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S"
        )

        # Rotating file handler (5 MB max, keep 5 backups)
        file_handler = RotatingFileHandler(
            log_file, maxBytes=5 * 1024 * 1024, backupCount=5, encoding="utf-8"
        )
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

        # Console handler (INFO and above)
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(logging.INFO)
        console_formatter = logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(message)s",
            datefmt="%H:%M:%S"
        )
        console_handler.setFormatter(console_formatter)
        root_logger.addHandler(console_handler)

        cls._initialized = True
        root_logger.info("Logging system initialized. Log file: %s", log_file)

    @staticmethod
    def get_logger(name: str) -> logging.Logger:
        """
        Get a named logger instance.
        
        Args:
            name: Logger name, typically the module name (e.g., 'IdeaGenerator').
        
        Returns:
            A configured logging.Logger instance.
        """
        return logging.getLogger(name)
