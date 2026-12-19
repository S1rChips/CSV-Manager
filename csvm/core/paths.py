"""Filesystem layout resolution.

:class:`PathResolver` is the single source of truth for where CSV Manager
stores configuration, servers, plugins, logs and SteamCMD. The base directory
resolves from (in order): the ``CSVM_HOME`` environment variable, ``/opt/csvm``
for root installs, otherwise ``~/.csvm``.
"""

from __future__ import annotations

import os
import pathlib
from typing import Optional

from csvm import constants


class PathResolver:
    """Resolves and prepares every directory used by the application."""

    def __init__(self, base_dir: Optional[str] = None) -> None:
        self._base = pathlib.Path(base_dir or self.default_base_dir())

    # -- resolution ---------------------------------------------------------

    @staticmethod
    def default_base_dir() -> str:
        """Return the default base directory for the current user."""
        env = os.environ.get(constants.HOME_ENV_VAR)
        if env:
            return env
        if hasattr(os, "geteuid") and os.geteuid() == 0:
            return "/opt/csvm"
        return str(pathlib.Path.home() / ".csvm")

    @property
    def base_dir(self) -> pathlib.Path:
        """The application base directory."""
        return self._base

    @property
    def config_file(self) -> pathlib.Path:
        """Panel configuration file path."""
        return self._base / constants.DIR_CONFIG_NAME

    @property
    def servers_root(self) -> pathlib.Path:
        """Root directory that holds installed CS2 servers."""
        return self._base / constants.DIR_SERVERS

    def server_dir(self, server_id: str) -> pathlib.Path:
        """Return the installation directory of one server."""
        return self.servers_root / server_id

    @property
    def servers_registry_file(self) -> pathlib.Path:
        """Path of the JSON registry holding server definitions."""
        return self._base / constants.FILE_SERVERS_REGISTRY

    @property
    def plugins_root(self) -> pathlib.Path:
        """Root directory for installed plugins."""
        return self._base / constants.DIR_PLUGINS

    def plugin_dir(self, plugin_name: str) -> pathlib.Path:
        """Return the directory of one installed plugin."""
        return self.plugins_root / plugin_name

    @property
    def plugin_registry_file(self) -> pathlib.Path:
        """Path of the JSON registry holding plugin enable state."""
        return self._base / constants.FILE_PLUGIN_REGISTRY

    @property
    def logs_dir(self) -> pathlib.Path:
        """Directory for application log files."""
        return self._base / constants.DIR_LOGS

    @property
    def log_file(self) -> pathlib.Path:
        """Main application log file."""
        return self.logs_dir / constants.LOG_FILE_NAME

    @property
    def steamcmd_dir(self) -> pathlib.Path:
        """Local SteamCMD installation directory."""
        return self._base / constants.DIR_STEAMCMD

    @property
    def steamcmd_binary(self) -> pathlib.Path:
        """SteamCMD executable path inside the managed directory."""
        return self.steamcmd_dir / constants.STEAMCMD_BINARY

    # -- preparation ---------------------------------------------------------

    def ensure_directories(self) -> None:
        """Create the full directory layout; safe to call repeatedly."""
        for path in (
            self._base,
            self.servers_root,
            self.plugins_root,
            self.logs_dir,
            self.steamcmd_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)
