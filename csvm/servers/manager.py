"""High level server management facade.

:class:`ServerManager` is the single entry point used by the web panel and the
CLI to create, install, update, delete, start, stop, inspect and command CS2
servers. It coordinates the registry, lifecycle, Steam modules and console.
"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable, Dict, List, Optional

from csvm import constants
from csvm.core.config import ConfigManager
from csvm.core.events import EventNames
from csvm.core.paths import PathResolver
from csvm.exceptions import ServerNotFoundError, ServerNotRunningError, ServerRunningError
from csvm.servers.lifecycle import ServerLifecycle
from csvm.servers.models import (
    LaunchOptions,
    Server,
    ServerConfig,
    ServerDefaults,
    ServerState,
    ServerSummary,
)
from csvm.servers.process import ProcessSupervisor
from csvm.servers.registry import ServerRegistry
from csvm.servers.rcon import RCONClient
from csvm.steam.installer import InstallProgress, InstallStage, ServerInstaller
from csvm.steam.uninstaller import ServerUninstaller
from csvm.steam.updater import ServerUpdater
from csvm.steam.validator import InstallValidator

log = logging.getLogger(__name__)

ProgressObserver = Callable[[InstallProgress], None]

CONFIGURABLE_FIELDS = (
    "name",
    "port",
    "map",
    "hostname",
    "startup_players",
    "rcon_enabled",
    "rcon_port",
    "rcon_password",
    "steam_account_token",
    "auto_restart",
    "extra_args",
)


class ServerManager:
    """Coordinates every server operation behind one facade."""

    def __init__(
        self,
        paths: PathResolver,
        config: ConfigManager,
        bus,
        registry: ServerRegistry,
        lifecycle: ServerLifecycle,
        installer: ServerInstaller,
        updater: ServerUpdater,
        uninstaller: ServerUninstaller,
        validator: InstallValidator,
    ) -> None:
        self._paths = paths
        self._config = config
        self._bus = bus
        self._registry = registry
        self._lifecycle = lifecycle
        self._installer = installer
        self._updater = updater
        self._uninstaller = uninstaller
        self._validator = validator

    # -- creation / deletion -------------------------------------------------

    def create_server(self, payload: Dict[str, object]) -> ServerConfig:
        """Create and register a new server from API payload data."""
        server_id = str(payload.get("id", "")).strip()
        config = ServerConfig(
            id=server_id,
            name=str(payload.get("name", "")).strip(),
            port=int(payload.get("port") or constants.CS2_DEFAULT_PORT),
            map=str(payload.get("map") or constants.CS2_DEFAULT_MAP),
            hostname=str(payload.get("hostname") or "").strip(),
            startup_players=int(payload.get("startup_players") or constants.CS2_DEFAULT_STARTUP_PLAYERS),
            rcon_enabled=bool(payload.get("rcon_enabled", True)),
            rcon_port=int(payload.get("rcon_port") or 0) or int(payload.get("port") or constants.CS2_DEFAULT_PORT),
            rcon_password=str(payload.get("rcon_password") or "").strip(),
            steam_account_token=str(payload.get("steam_account_token") or "").strip(),
            auto_restart=bool(payload.get("auto_restart", False)),
            extra_args=str(payload.get("extra_args") or "").strip(),
        )
        if not config.rcon_password:
            config.rcon_password = ServerDefaults.rcon_password()
        config.validate()
        self._registry.add(config)
        self._bus.publish(EventNames.SERVER_CREATED, server_id=config.id)
        return config

    def delete_server(self, server_id: str, *, remove_files: bool = True) -> None:
        """Delete a server; optionally wipe its installation directory."""
        if self._lifecycle.state_of(server_id) is ServerState.RUNNING:
            raise ServerRunningError(detail=server_id)
        if remove_files:
            self._uninstaller.remove(server_id)
        self._registry.remove(server_id)
        self._bus.publish(EventNames.SERVER_REMOVED, server_id=server_id)
        log.info("Server %s deleted (files removed: %s)", server_id, remove_files)

    # -- installation / update ---------------------------------------------------

    def _install_observer(self, server_id: str) -> ProgressObserver:
        """Observer that syncs registry state with job progress."""

        def observe(job: InstallProgress) -> None:
            if job.stage is InstallStage.DONE:
                try:
                    self._validator.validate(server_id)
                    self._registry.patch(server_id, state=ServerState.STOPPED.value)
                except Exception:
                    self._registry.patch(server_id, state=ServerState.ERROR.value)
            elif job.stage is InstallStage.FAILED:
                self._registry.patch(server_id, state=ServerState.ERROR.value)

        return observe

    def install_server(
        self,
        server_id: str,
        *,
        validate: bool = True,
        background: bool = True,
    ) -> Dict[str, object]:
        """Install CS2 files for ``server_id`` (background by default)."""
        self._registry.get(server_id)  # raises when unknown
        if self._lifecycle.state_of(server_id) is ServerState.RUNNING:
            raise ServerRunningError(detail=server_id)
        self._registry.patch(server_id, state=ServerState.INSTALLING.value)
        if background:
            job = self._installer.install_async(
                server_id, validate=validate, progress_cb=self._install_observer(server_id)
            )
            return job.to_dict()
        job = self._installer.install(server_id, validate=validate, progress_cb=self._install_observer(server_id))
        return job.to_dict()

    def update_server(
        self,
        server_id: str,
        *,
        validate: bool = False,
        progress_cb: Optional[Callable[[float, str], None]] = None,
    ) -> None:
        """Update the server to the latest Steam build (blocking)."""
        self._registry.get(server_id)
        if self._lifecycle.state_of(server_id) is ServerState.RUNNING:
            raise ServerRunningError(detail=server_id)
        self._registry.patch(server_id, state=ServerState.UPDATING.value)
        install_dir = self._paths.server_dir(server_id)
        try:
            self._updater.update(server_id, install_dir, validate=validate, progress_cb=progress_cb)
            self._registry.patch(server_id, state=ServerState.STOPPED.value)
        except Exception:
            self._registry.patch(server_id, state=ServerState.ERROR.value)
            raise

    def installation_jobs(self, limit: int = 20) -> List[Dict[str, object]]:
        """Recent and running installation jobs."""
        return [job.to_dict() for job in self._installer.jobs.all(limit)]

    # -- lifecycle -----------------------------------------------------------------

    def start_server(self, server_id: str) -> Server:
        """Start the dedicated server process."""
        server = self._lifecycle.start(server_id)
        self._ensure_watcher()
        return server

    def stop_server(self, server_id: str) -> Server:
        """Stop the dedicated server process."""
        return self._lifecycle.stop(server_id)

    def restart_server(self, server_id: str) -> Server:
        """Restart the dedicated server process."""
        server = self._lifecycle.restart(server_id)
        self._ensure_watcher()
        return server

    def _ensure_watcher(self) -> None:
        """Activate the auto restart watcher once a server exists."""
        self._supervisor_start_watcher()

    def _supervisor_start_watcher(self) -> None:
        supervisor: ProcessSupervisor = self._supervisor
        supervisor.start_watching(lambda sid: self._lifecycle.restart(sid))

    @property
    def _supervisor(self) -> ProcessSupervisor:
        """Expose the lifecycle supervisor (private wiring helper)."""
        return self._lifecycle._supervisor  # noqa: SLF001 - intentional internal use

    # -- queries --------------------------------------------------------------------

    def get_server(self, server_id: str) -> Server:
        """Full server view with live state."""
        return self._lifecycle.build_server_view(server_id)

    def server_detail(self, server_id: str) -> Dict[str, object]:
        """Detailed API payload including config and runtime state."""
        server = self.get_server(server_id)
        data = server.config.redacted()
        data["state"] = server.state.value
        data["pid"] = server.pid
        data["installed"] = self._validator.binary_path(server_id).is_file()
        data["install_dir"] = str(self._paths.server_dir(server_id))
        return data

    def list_servers(self) -> List[Dict[str, object]]:
        """Summaries for every registered server."""
        summaries: List[Dict[str, object]] = []
        for config in self._registry.list():
            server = self.get_server(config.id)
            summaries.append(server.to_summary().to_dict())
        return summaries

    def launch_preview(self, server_id: str) -> List[str]:
        """The exact command line that would be used to launch the server."""
        config = self._registry.get(server_id)
        launch = LaunchOptions.build(config, self._paths.server_dir(server_id))
        return launch.command

    # -- console and RCON ----------------------------------------------------------------

    def console_lines(self, server_id: str, after: int = 0, tail: int = 0) -> List[Dict[str, object]]:
        """Console lines after a sequence marker, or the last ``tail`` lines."""
        buffer = self._supervisor.console(server_id)
        if buffer is None:
            return []
        if after > 0:
            lines = buffer.since(after)
        elif tail > 0:
            lines = buffer.tail(tail)
        else:
            lines = buffer.tail(200)
        return [line.to_dict() for line in lines]

    def send_rcon(self, server_id: str, command_line: str) -> str:
        """Send one RCON command to a running server."""
        config = self._registry.get(server_id)
        if not self._supervisor.is_running(server_id):
            raise ServerNotRunningError(detail=server_id)
        if not config.rcon_enabled:
            raise ServerNotRunningError(detail="RCON disabled for this server")
        port = config.rcon_port or config.port
        with RCONClient("127.0.0.1", port, config.rcon_password) as client:
            return client.command(command_line)

    # -- helpers ---------------------------------------------------------------------------

    def server_dir(self, server_id: str) -> Path:
        """Installation directory of ``server_id``."""
        return self._paths.server_dir(server_id)

    def assert_exists(self, server_id: str) -> ServerConfig:
        """Raise :class:`ServerNotFoundError` when unknown."""
        if not self._registry.find(server_id):
            raise ServerNotFoundError(detail=server_id)
        return self._registry.get(server_id)
