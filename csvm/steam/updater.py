"""Server file updates via SteamCMD."""

from __future__ import annotations

import logging
from typing import Callable, Optional

from csvm import constants
from csvm.core.config import ConfigManager
from csvm.core.events import EventNames
from csvm.exceptions import UpdateError
from csvm.steam.steamcmd import SteamCMDManager

log = logging.getLogger(__name__)


class UpdateReporter:
    """Simple callback adapter used during updates."""

    def __init__(self, on_progress: Optional[Callable[[float, str], None]] = None) -> None:
        self._on_progress = on_progress

    def progress(self, percent: float, stage: str) -> None:
        """Forward progress when an observer is attached."""
        if self._on_progress is not None:
            self._on_progress(percent, stage)


class ServerUpdater:
    """Executes SteamCMD updates for installed servers."""

    def __init__(self, steamcmd: SteamCMDManager, config: ConfigManager, bus) -> None:
        self._steamcmd = steamcmd
        self._config = config
        self._bus = bus

    def update(
        self,
        server_id: str,
        install_dir,
        *,
        validate: bool = False,
        progress_cb: Optional[Callable[[float, str], None]] = None,
    ) -> None:
        """Update the server app to the latest Steam build.

        Raises :class:`UpdateError` when SteamCMD fails.
        """
        self._bus.publish("server.update_started", server_id=server_id)
        reporter = UpdateReporter(progress_cb)
        try:
            self._steamcmd.run_install(
                install_dir,
                constants.CS2_APP_ID,
                validate=validate,
                progress_cb=reporter.progress,
            )
        except Exception as exc:
            self._bus.publish("server.update_failed", server_id=server_id, error=str(exc))
            raise UpdateError(detail=str(exc)) from exc
        self._bus.publish("server.update_finished", server_id=server_id)
        log.info("Server %s updated to latest build", server_id)
