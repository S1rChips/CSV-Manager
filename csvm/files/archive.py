"""Archive creation and extraction plus short term archive storage."""

from __future__ import annotations

import logging
import pathlib
import tarfile
import time
import zipfile
from typing import Optional

from csvm.exceptions import ArchiveError, FileAccessError
from csvm.files.safety import PathSafety

log = logging.getLogger(__name__)

SUPPORTED_SUFFIXES = (".tar.gz", ".tgz", ".tar", ".zip")


class ArchiveHandler:
    """Creates tar.gz archives and extracts supported archive formats."""

    def __init__(self, safety: Optional[PathSafety] = None) -> None:
        self._safety = safety

    def create_tar_gz(self, source_dir: pathlib.Path, out_path: pathlib.Path) -> pathlib.Path:
        """Compress ``source_dir`` into ``out_path`` (tar.gz)."""
        if not source_dir.is_dir():
            raise ArchiveError(detail=f"source is not a directory: {source_dir}")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        try:
            with tarfile.open(out_path, "w:gz") as tar:
                tar.add(str(source_dir), arcname=pathlib.Path(source_dir).name)
        except (OSError, tarfile.TarError) as exc:
            out_path.unlink(missing_ok=True)
            raise ArchiveError(detail=str(exc)) from exc
        log.info("Created archive %s", out_path)
        return out_path

    def extract(self, archive_path: pathlib.Path, dest_dir: pathlib.Path) -> pathlib.Path:
        """Extract a zip or tar archive into ``dest_dir``."""
        dest_dir.mkdir(parents=True, exist_ok=True)
        name = archive_path.name.lower()
        try:
            if name.endswith(".zip"):
                self._extract_zip(archive_path, dest_dir)
            elif name.endswith(SUPPORTED_SUFFIXES):
                self._extract_tar(archive_path, dest_dir)
            else:
                raise ArchiveError(detail=f"unsupported archive type: {archive_path.name}")
        except (OSError, zipfile.BadZipFile, tarfile.TarError) as exc:
            raise ArchiveError(detail=str(exc)) from exc
        return dest_dir

    def _extract_zip(self, archive: pathlib.Path, dest: pathlib.Path) -> None:
        with zipfile.ZipFile(archive) as bundle:
            for member in bundle.namelist():
                target = (dest / member).resolve()
                if dest.resolve() not in target.parents and target != dest.resolve():
                    raise ArchiveError(detail=f"unsafe zip member: {member}")
            bundle.extractall(dest)

    def _extract_tar(self, archive: pathlib.Path, dest: pathlib.Path) -> None:
        with tarfile.open(archive, "r:*") as tar:
            for member in tar.getmembers():
                target = (dest / member.name).resolve()
                if dest.resolve() not in target.parents and target != dest.resolve():
                    raise ArchiveError(detail=f"unsafe tar member: {member.name}")
            tar.extractall(dest)


class ArchiveStore:
    """Manages generated download archives with retention cleanup."""

    def __init__(self, store_dir: pathlib.Path, retention_seconds: int = 3600) -> None:
        self._dir = pathlib.Path(store_dir)
        self._retention = retention_seconds

    def prepare(self) -> pathlib.Path:
        """Ensure the archive store directory exists."""
        self._dir.mkdir(parents=True, exist_ok=True)
        return self._dir

    def build(self, source_dir: pathlib.Path, archive_name: str) -> pathlib.Path:
        """Create ``archive_name`` from ``source_dir`` and prune old files."""
        self.prepare()
        self.cleanup()
        out = self._dir / f"{archive_name}.tar.gz"
        handler = ArchiveHandler()
        return handler.create_tar_gz(source_dir, out)

    def cleanup(self, now: Optional[float] = None) -> int:
        """Delete archives older than the retention window; returns count."""
        now = time.time() if now is None else now
        removed = 0
        if not self._dir.exists():
            return removed
        for item in self._dir.glob("*.tar.gz"):
            try:
                if now - item.stat().st_mtime > self._retention:
                    item.unlink()
                    removed += 1
            except OSError:  # pragma: no cover
                continue
        return removed
