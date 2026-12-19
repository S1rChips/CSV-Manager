"""Directory browsing for the web file manager."""

from __future__ import annotations

import os
import pathlib
from dataclasses import dataclass
from typing import List

from csvm.exceptions import FileAccessError
from csvm.files.safety import PathSafety


@dataclass
class FileEntry:
    """One row of the file manager listing."""

    name: str
    relpath: str
    is_dir: bool
    size: int = 0
    mtime: int = 0
    permissions: str = ""
    is_text: bool = False

    def to_dict(self) -> dict:
        """Serialise the entry for API responses."""
        return {
            "name": self.name,
            "path": self.relpath,
            "is_dir": self.is_dir,
            "size": self.size,
            "mtime": self.mtime,
            "permissions": self.permissions,
            "is_text": self.is_text,
        }


class FileBrowser:
    """Lists directories with metadata, directories first."""

    HIDDEN_SKIP = {".steam_root"}

    def __init__(self, safety: PathSafety) -> None:
        self._safety = safety

    def list(self, relative: str = "") -> List[FileEntry]:
        """Return entries of one directory sorted for display."""
        directory = self._safety.resolve(relative)
        self._safety.ensure_exists(directory)
        if not directory.is_dir():
            raise FileAccessError(detail=f"not a directory: {relative}")
        entries: List[FileEntry] = []
        try:
            with os.scandir(directory) as scan:
                children = sorted(scan, key=lambda e: e.name.lower())
        except OSError as exc:
            raise FileAccessError(detail=str(exc)) from exc
        for child in children:
            if child.name in self.HIDDEN_SKIP:
                continue
            entries.append(self._entry_for(child))
        entries.sort(key=lambda e: (not e.is_dir, e.name.lower()))
        return entries

    def _entry_for(self, child: os.DirEntry) -> FileEntry:
        relpath = self._safety.relative_to_root(pathlib.Path(child.path))
        is_dir = child.is_dir(follow_symlinks=False)
        try:
            stat = child.stat(follow_symlinks=False)
        except OSError:
            stat = None
        size = stat.st_size if stat and not is_dir else 0
        mtime = int(stat.st_mtime) if stat else 0
        permissions = oct(stat.st_mode)[-3:] if stat else ""
        is_text = (not is_dir) and PathSafety.is_text_file(pathlib.Path(child.path))
        return FileEntry(
            name=child.name,
            relpath=relpath,
            is_dir=is_dir,
            size=size,
            mtime=mtime,
            permissions=permissions,
            is_text=is_text,
        )

    def breadcrumbs(self, relative: str) -> List[dict]:
        """Return crumb segments (path + name) for UI navigation."""
        crumbs = [{"path": "", "name": "root"}]
        current = ""
        for part in [p for p in (relative or "").split("/") if p]:
            current = f"{current}/{part}" if current else part
            crumbs.append({"path": current, "name": part})
        return crumbs
