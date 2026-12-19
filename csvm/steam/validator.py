"""Post installation validation of CS2 server files."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from csvm import constants
from csvm.core.paths import PathResolver
from csvm.exceptions import InstallationError
from csvm.steam.manifests import AppManifestParser

log = logging.getLogger(__name__)


@dataclass
class InstallCheckResult:
    """Outcome of validating one server installation."""

    server_id: str
    binary_present: bool = False
    manifest_present: bool = False
    cfg_present: bool = False
    build_id: str = ""
    problems: list = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Whether the installation passed every required check."""
        return self.binary_present and self.manifest_present and self.cfg_present


class InstallValidator:
    """Checks that a CS2 dedicated server installation is complete."""

    def __init__(self, paths: PathResolver) -> None:
        self._paths = paths
        self._manifests = AppManifestParser()

    def check(self, server_id: str) -> InstallCheckResult:
        """Return a detailed check result without raising."""
        install_dir = self._paths.server_dir(server_id)
        result = InstallCheckResult(server_id=server_id)
        binary = install_dir / constants.CS2_BINARY_RELPATH
        result.binary_present = binary.is_file()
        if not result.binary_present:
            result.problems.append(f"missing dedicated binary: {binary}")
        manifest = install_dir / "steamapps" / f"appmanifest_{constants.CS2_APP_ID}.acf"
        result.manifest_present = manifest.is_file()
        if result.manifest_present:
            result.build_id = self._manifests.build_id(manifest) or ""
        else:
            result.problems.append("missing Steam app manifest")
        cfg_dir = install_dir / constants.CS2_CFG_RELPATH
        result.cfg_present = cfg_dir.is_dir()
        if not result.cfg_present:
            result.problems.append(f"missing config directory: {cfg_dir}")
        return result

    def validate(self, server_id: str) -> InstallCheckResult:
        """Like :meth:`check` but raises :class:`InstallationError` on failure."""
        result = self.check(server_id)
        if not result.ok:
            raise InstallationError(detail="; ".join(result.problems))
        log.info("Server %s installation validated (build %s)", server_id, result.build_id or "unknown")
        return result

    def binary_path(self, server_id: str) -> Path:
        """Return the dedicated server binary path for ``server_id``."""
        return self._paths.server_dir(server_id) / constants.CS2_BINARY_RELPATH
