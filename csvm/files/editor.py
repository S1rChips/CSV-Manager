"""Configuration file editing with automatic backups."""

from __future__ import annotations

import logging
import pathlib
import shutil
from typing import List

from csvm import constants
from csvm.exceptions import FileAccessError
from csvm.files.safety import PathSafety

log = logging.getLogger(__name__)

TEXT_SUFFIXES = {".cfg", ".txt", ".json", ".vdf", ".ini", ".log", ".md", ".yaml", ".yml"}


class BackupManager:
    """Creates single generation ``.csvm.bak`` copies before overwriting."""

    SUFFIX = ".csvm.bak"

    def __init__(self, safety: PathSafety) -> None:
        self._safety = safety

    def make_backup(self, relative: str) -> pathlib.Path:
        """Copy ``relative`` to a backup file inside the same directory."""
        source = self._safety.resolve(relative)
        self._safety.ensure_exists(source)
        if not source.is_file():
            raise FileAccessError(detail=f"cannot back up a directory: {relative}")
        backup = source.with_name(source.name + self.SUFFIX)
        try:
            shutil.copy2(source, backup)
        except OSError as exc:
            raise FileAccessError(detail=str(exc)) from exc
        log.debug("Created backup %s", backup)
        return backup


class ConfigEditor:
    """Reads and writes text configuration files with backup support."""

    def __init__(self, safety: PathSafety) -> None:
        self._safety = safety
        self._backups = BackupManager(safety)

    def known_config_files(self) -> List[str]:
        """Config files of interest for a CS2 dedicated server."""
        cfg_rel = constants.CS2_CFG_RELPATH
        candidates = [
            f"{cfg_rel}/{constants.CS2_SERVER_CFG}",
            f"{cfg_rel}/autoexec.cfg",
            f"{cfg_rel}/gamemode_competitive.cfg",
            f"{cfg_rel}/gamemode_casual.cfg",
        ]
        existing: List[str] = []
        for rel in candidates:
            path = self._safety.resolve(rel)
            if path.is_file():
                existing.append(rel)
        return existing

    def read(self, relative: str) -> str:
        """Return the text content of ``relative`` with encoding fallback."""
        path = self._safety.resolve(relative)
        self._safety.ensure_exists(path)
        if not path.is_file():
            raise FileAccessError(detail=f"not a file: {relative}")
        if not PathSafety.is_text_file(path):
            raise FileAccessError(detail=f"not a text file: {relative}")
        try:
            return path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            return path.read_text(encoding="utf-8", errors="replace")

    def write(self, relative: str, content: str) -> None:
        """Back up and overwrite ``relative`` with ``content``."""
        path = self._safety.resolve(relative)
        if path.exists() and path.is_file():
            self._backups.make_backup(relative)
        elif not path.exists():
            path.parent.mkdir(parents=True, exist_ok=True)
        try:
            path.write_text(content, encoding="utf-8")
        except OSError as exc:
            raise FileAccessError(detail=str(exc)) from exc
        log.info("Wrote config file %s", relative)

    @property
    def backups(self) -> BackupManager:
        """Access to the backup manager for explicit backup requests."""
        return self._backups
