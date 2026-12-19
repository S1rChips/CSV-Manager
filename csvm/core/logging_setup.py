"""Centralised logging setup for the whole application."""

from __future__ import annotations

import logging
import logging.handlers
import pathlib
from typing import Optional

from csvm import constants


class LoggerFactory:
    """Configures the root logger once and returns namespaced children."""

    _configured: bool = False

    @classmethod
    def configure(
        cls,
        log_file: Optional[pathlib.Path] = None,
        *,
        level: int = logging.INFO,
        console: bool = True,
    ) -> logging.Logger:
        """Configure formatting, rotating file and optional console output."""
        root = logging.getLogger("csvm")
        if cls._configured:
            return root
        root.setLevel(level)
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )

        if log_file is not None:
            log_file.parent.mkdir(parents=True, exist_ok=True)
            file_handler = logging.handlers.RotatingFileHandler(
                log_file,
                maxBytes=constants.LOG_MAX_BYTES,
                backupCount=constants.LOG_BACKUP_COUNT,
                encoding="utf-8",
            )
            file_handler.setFormatter(formatter)
            root.addHandler(file_handler)

        if console:
            stream_handler = logging.StreamHandler()
            stream_handler.setFormatter(formatter)
            root.addHandler(stream_handler)

        cls._configured = True
        return root

    @staticmethod
    def for_module(name: str) -> logging.Logger:
        """Return a child logger within the ``csvm`` namespace."""
        return logging.getLogger(f"csvm.{name}")
