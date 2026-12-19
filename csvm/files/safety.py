"""Filesystem guards that keep every file operation inside its server root."""

from __future__ import annotations

import pathlib

from csvm.exceptions import FileAccessError, PathTraversalError


class PathSafety:
    """Resolves user supplied relative paths and blocks traversal attempts."""

    def __init__(self, root: pathlib.Path) -> None:
        self._root = pathlib.Path(root).resolve()

    @property
    def root(self) -> pathlib.Path:
        """The absolute root directory all operations are confined to."""
        return self._root

    def resolve(self, relative: str) -> pathlib.Path:
        """Resolve ``relative`` under the root, raising on traversal."""
        cleaned = (relative or "").strip().replace("\\", "/")
        if cleaned in ("", "."):
            return self._root
        if cleaned.startswith("/") or cleaned.startswith("~"):
            raise PathTraversalError(detail=cleaned)
        candidate = (self._root / cleaned).resolve()
        if candidate != self._root and self._root not in candidate.parents:
            raise PathTraversalError(detail=cleaned)
        return candidate

    def relative_to_root(self, path: pathlib.Path) -> str:
        """Render an absolute path back as a root relative string."""
        try:
            return str(path.resolve().relative_to(self._root))
        except ValueError as exc:
            raise PathTraversalError(detail=str(path)) from exc

    def ensure_exists(self, path: pathlib.Path) -> pathlib.Path:
        """Raise :class:`FileAccessError` when ``path`` does not exist."""
        if not path.exists():
            raise FileAccessError(detail=f"not found: {self.relative_to_root(path)}")
        return path

    @staticmethod
    def is_text_file(path: pathlib.Path, probe_bytes: int = 4096) -> bool:
        """Heuristic text detection used before opening files in the editor."""
        try:
            with open(path, "rb") as handle:
                chunk = handle.read(probe_bytes)
        except OSError:
            return False
        if b"\x00" in chunk:
            return False
        try:
            chunk.decode("utf-8")
            return True
        except UnicodeDecodeError:
            return False
