"""File management facade for the web panel."""

from __future__ import annotations

import logging
import pathlib
import shutil
from typing import List, Optional, Tuple

from csvm.core.config import ConfigManager
from csvm.core.paths import PathResolver
from csvm.exceptions import FileAccessError
from csvm.files.archive import ArchiveHandler, ArchiveStore
from csvm.files.browser import FileBrowser, FileEntry
from csvm.files.editor import BackupManager, ConfigEditor
from csvm.files.safety import PathSafety
from csvm.files.transfer import FileDownloader, FileUploader

log = logging.getLogger(__name__)


class FileManager:
    """All file operations exposed to the panel, scoped per server.

    Every method takes a ``server_id`` and a server relative ``path``; the
    :class:`PathSafety` guard guarantees nothing escapes the server directory.
    """

    def __init__(self, paths: PathResolver, config: ConfigManager) -> None:
        self._paths = paths
        self._config = config
        self._archive_store = ArchiveStore(paths.base_dir / "archives")

    # -- internals -------------------------------------------------------------

    def _safety(self, server_id: str) -> PathSafety:
        root = self._paths.server_dir(server_id)
        root.mkdir(parents=True, exist_ok=True)
        return PathSafety(root)

    def _browser(self, server_id: str) -> FileBrowser:
        return FileBrowser(self._safety(server_id))

    def _editor(self, server_id: str) -> ConfigEditor:
        return ConfigEditor(self._safety(server_id))

    # -- browsing ----------------------------------------------------------------

    def list_files(self, server_id: str, path: str = "") -> List[FileEntry]:
        """List one directory of the server tree."""
        return self._browser(server_id).list(path)

    def breadcrumbs(self, server_id: str, path: str = "") -> List[dict]:
        """Breadcrumb segments for the file manager UI."""
        return self._browser(server_id).breadcrumbs(path)

    def exists(self, server_id: str, path: str) -> bool:
        """Whether ``path`` exists inside the server tree."""
        try:
            return self._safety(server_id).resolve(path).exists()
        except Exception:
            return False

    # -- content -------------------------------------------------------------------

    def read_file(self, server_id: str, path: str) -> str:
        """Read a text file for the editor."""
        return self._editor(server_id).read(path)

    def write_file(self, server_id: str, path: str, content: str) -> None:
        """Back up and write a text file."""
        self._editor(server_id).write(path, content)

    def config_files(self, server_id: str) -> List[str]:
        """Known interesting configuration files of the server."""
        return self._editor(server_id).known_config_files()

    def backup_file(self, server_id: str, path: str) -> str:
        """Create an explicit backup of ``path``."""
        backup = BackupManager(self._safety(server_id)).make_backup(path)
        return self._safety(server_id).relative_to_root(backup)

    # -- structure ops ----------------------------------------------------------------

    def make_dir(self, server_id: str, path: str, name: str) -> str:
        """Create a directory and return its relative path."""
        safety = self._safety(server_id)
        target = safety.resolve(f"{path}/{name}".strip("/"))
        try:
            target.mkdir(parents=True, exist_ok=False)
        except FileExistsError as exc:
            raise FileAccessError(detail=f"already exists: {name}") from exc
        except OSError as exc:
            raise FileAccessError(detail=str(exc)) from exc
        return safety.relative_to_root(target)

    def rename(self, server_id: str, path: str, new_name: str) -> str:
        """Rename/move ``path`` to a sibling with ``new_name``."""
        safety = self._safety(server_id)
        source = safety.resolve(path)
        safety.ensure_exists(source)
        target = source.with_name(new_name)
        if safety.root not in target.resolve().parents and target.resolve() != safety.root:
            raise FileAccessError(detail="rename target escapes the server root")
        try:
            source.rename(target)
        except OSError as exc:
            raise FileAccessError(detail=str(exc)) from exc
        return safety.relative_to_root(target)

    def delete(self, server_id: str, path: str) -> None:
        """Delete a file or a directory tree inside the server root."""
        safety = self._safety(server_id)
        target = safety.resolve(path)
        safety.ensure_exists(target)
        if target == safety.root:
            raise FileAccessError(detail="refusing to delete the server root")
        try:
            if target.is_dir() and not target.is_symlink():
                shutil.rmtree(target)
            else:
                target.unlink()
        except OSError as exc:
            raise FileAccessError(detail=str(exc)) from exc
        log.info("Deleted %s (server %s)", path, server_id)

    # -- transfers ---------------------------------------------------------------------

    def upload(self, server_id: str, directory: str, filename: str, stream) -> Tuple[str, int]:
        """Store an uploaded file and return (relpath, bytes)."""
        uploader = FileUploader(self._safety(server_id))
        return uploader.save(directory, filename, stream)

    def download_target(self, server_id: str, path: str) -> Tuple[pathlib.Path, str, int]:
        """Resolve a file for HTTP download."""
        return FileDownloader(self._safety(server_id)).open_download(path)

    def server_archive(self, server_id: str) -> pathlib.Path:
        """Create (or reuse) a tar.gz archive of the whole server directory."""
        root = self._paths.server_dir(server_id)
        if not root.is_dir():
            raise FileAccessError(detail=f"server directory missing: {server_id}")
        return self._archive_store.build(root, f"{server_id}-files")

    # -- archives -------------------------------------------------------------------------

    def extract_archive(self, server_id: str, path: str) -> str:
        """Extract ``path`` (zip/tar) into its parent directory."""
        safety = self._safety(server_id)
        archive = safety.resolve(path)
        safety.ensure_exists(archive)
        dest = archive.parent
        ArchiveHandler(safety).extract(archive, dest)
        return safety.relative_to_root(dest)

    def extract_upload(self, server_id: str, directory: str, filename: str, stream) -> str:
        """Upload an archive and extract it immediately."""
        stored, _ = self.upload(server_id, directory, filename, stream)
        return self.extract_archive(server_id, stored)
