"""Server lifecycle orchestration: start, stop, restart, state."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Optional

from csvm.core.events import EventNames
from csvm.core.paths import PathResolver
from csvm.exceptions import (
    ServerNotRunningError,
    ServerRunningError,
    ServerStateError,
)
from csvm.servers.models import LaunchOptions, Server, ServerState
from csvm.servers.process import ProcessSupervisor
from csvm.servers.registry import ServerRegistry
from csvm.steam.validator import InstallValidator
from csvm.utils.datetime_utils import timezone_utc

log = logging.getLogger(__name__)


class ServerLifecycle:
    """Transitions servers between lifecycle states safely."""

    def __init__(
        self,
        registry: ServerRegistry,
        supervisor: ProcessSupervisor,
        paths: PathResolver,
        bus,
    ) -> None:
        self._registry = registry
        self._supervisor = supervisor
        self._paths = paths
        self._bus = bus
        self._validator = InstallValidator(paths)

    def build_server_view(self, server_id: str) -> Server:
        """Compose a :class:`Server` entity with live state."""
        config = self._registry.get(server_id)
        server = Server(config=config)
        if self._supervisor.is_running(server_id):
            server.state = ServerState.RUNNING
            server.pid = self._supervisor.pid(server_id)
            entry = self._supervisor.entry(server_id)
            if entry is not None:
                server.started_at = entry.started_at
        elif not self._validator.binary_path(server_id).is_file():
            server.state = ServerState.parse(config.state)
            if server.state not in (ServerState.INSTALLING, ServerState.NOT_INSTALLED):
                server.state = ServerState.STOPPED
        else:
            stored = ServerState.parse(config.state)
            server.state = ServerState.NOT_INSTALLED if stored == ServerState.NOT_INSTALLED else ServerState.STOPPED
        return server

    def start(self, server_id: str) -> Server:
        """Start the dedicated server process."""
        config = self._registry.get(server_id)
        if self._supervisor.is_running(server_id):
            raise ServerRunningError(detail=server_id)
        launch = LaunchOptions.build(config, self._paths.server_dir(server_id))
        entry = self._supervisor.start(config, launch)
        self._registry.patch(server_id, state=ServerState.RUNNING.value)
        self._bus.publish(
            EventNames.SERVER_STARTED, server_id=server_id, pid=entry.pid
        )
        log.info("Server %s is running (pid %s)", server_id, entry.pid)
        return self.build_server_view(server_id)

    def stop(self, server_id: str) -> Server:
        """Stop the dedicated server process."""
        if not self._supervisor.is_running(server_id):
            raise ServerNotRunningError(detail=server_id)
        self._supervisor.stop(server_id)
        self._registry.patch(server_id, state=ServerState.STOPPED.value)
        return self.build_server_view(server_id)

    def restart(self, server_id: str) -> Server:
        """Restart the server, tolerating an already stopped state."""
        if self._supervisor.is_running(server_id):
            self.stop(server_id)
        return self.start(server_id)

    def state_of(self, server_id: str) -> ServerState:
        """Current effective state of ``server_id``."""
        return self.build_server_view(server_id).state

    def mark_state(self, server_id: str, state: ServerState) -> None:
        """Persist a state transition performed by other subsystems."""
        if state is ServerState.RUNNING:
            raise ServerStateError(detail="running state is owned by the supervisor")
        self._registry.patch(server_id, state=state.value)
