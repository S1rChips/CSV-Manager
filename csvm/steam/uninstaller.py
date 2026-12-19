"""Safe removal of installed server files."""

from __future__ import annotations

import logging
import pathlib
import shutil
import time
from typing import Optional

from csvm.core.paths import PathResolver
from csvm.exceptions import UninstallError

log = logging.getLogger(__name__)


class RemovalTarget:
    """Validated view of a directory that is allowed to be removed."""

    def __init__(self, directory: pathlib.Path, servers_root: pathlib.Path) -> None:
        resolved = directory.resolve()
        root = servers_root.resolve()
        if resolved == root:
            raise UninstallError(detail="refusing to remove the servers root itself")
        if root not in resolved.parents:
            raise UninstallError(detail="directory is outside the managed servers root")
        self.directory = resolved


class ServerUninstaller:
    """Deletes server installation directories with safety guards."""

    RETRY_ATTEMPTS = 3

    def __init__(self, paths: PathResolver) -> None:
        self._paths = paths

    def remove(self, server_id: str) -> Optional[pathlib.Path]:
        """Remove the install directory of ``server_id``.

        Returns the removed path. Raises :class:`UninstallError` when the
        directory is protected or cannot be deleted after retries.
        """
        directory = self._paths.server_dir(server_id)
        if not directory.exists():
            log.warning("Server directory for %s already absent", server_id)
            return None
        target = RemovalTarget(directory, self._paths.servers_root)
        last_error: Optional[Exception] = None
        for attempt in range(1, self.RETRY_ATTEMPTS + 1):
            try:
                shutil.rmtree(target.directory)
                return target.directory
            except OSError as exc:
                last_error = exc
                log.warning(
                    "Removal attempt %s for %s failed: %s", attempt, server_id, exc
                )
                time.sleep(0.6 * attempt)
        raise UninstallError(detail=f"{target.directory}: {last_error}")
