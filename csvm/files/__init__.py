"""File manager subsystem: browsing, editing, transfers and archives."""

from __future__ import annotations

from csvm.files.archive import ArchiveHandler, ArchiveStore
from csvm.files.browser import FileBrowser, FileEntry
from csvm.files.editor import BackupManager, ConfigEditor
from csvm.files.manager import FileManager
from csvm.files.safety import PathSafety
from csvm.files.transfer import FileDownloader, FileUploader

__all__ = [
    "ArchiveHandler",
    "ArchiveStore",
    "BackupManager",
    "ConfigEditor",
    "FileBrowser",
    "FileDownloader",
    "FileEntry",
    "FileManager",
    "FileUploader",
    "PathSafety",
]
