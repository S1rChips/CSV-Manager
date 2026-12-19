"""Upload and download transfer helpers for the file manager."""

from __future__ import annotations

import logging
import pathlib
from typing import Tuple

from csvm import constants
from csvm.exceptions import FileAccessError
from csvm.files.safety import PathSafety

log = logging.getLogger(__name__)


class FileUploader:
    """Saves uploaded files into the server tree with size limits."""

    CHUNK = 1024 * 256

    def __init__(self, safety: PathSafety, max_bytes: int = constants.UPLOAD_MAX_BYTES) -> None:
        self._safety = safety
        self._max = max_bytes

    def save(self, directory: str, filename: str, stream) -> Tuple[str, int]:
        """Persist one upload; ``stream`` is a binary file-like object.

        Returns the stored relative path and byte count. Raises
        :class:`FileAccessError` when the payload exceeds the size limit.
        """
        target_dir = self._safety.resolve(directory)
        target_dir.mkdir(parents=True, exist_ok=True)
        target = self._safety.resolve(f"{directory}/{filename}".strip("/"))
        if target.is_dir():
            raise FileAccessError(detail=f"target is a directory: {filename}")
        written = 0
        try:
            with open(target, "wb") as handle:
                while True:
                    chunk = stream.read(self.CHUNK)
                    if not chunk:
                        break
                    written += len(chunk)
                    if written > self._max:
                        raise FileAccessError(detail="upload exceeds size limit")
                    handle.write(chunk)
        except OSError as exc:
            raise FileAccessError(detail=str(exc)) from exc
        log.info("Saved upload %s (%d bytes)", target.name, written)
        return self._safety.relative_to_root(target), written


class FileDownloader:
    """Prepares files for HTTP download responses."""

    def __init__(self, safety: PathSafety) -> None:
        self._safety = safety

    def open_download(self, relative: str) -> Tuple[pathlib.Path, str, int]:
        """Return (absolute path, filename, size) for ``relative``."""
        path = self._safety.resolve(relative)
        self._safety.ensure_exists(path)
        if not path.is_file():
            raise FileAccessError(detail=f"not a file: {relative}")
        size = path.stat().st_size
        return path, path.name, size
