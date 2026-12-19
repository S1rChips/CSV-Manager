"""Dedicated server process supervision.

:class:`ProcessSupervisor` owns every running CS2 process: launching with the
right environment, capturing console output, applying graceful shutdown and
optionally restarting crashed servers automatically.
"""

from __future__ import annotations

import logging
import os
import signal
import subprocess
import threading
import time
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional

from csvm.core.config import ConfigManager
from csvm.core.events import EventNames
from csvm.core.paths import PathResolver
from csvm.exceptions import ServerRunningError, ServerStateError
from csvm.servers.console import ConsoleBuffer
from csvm.servers.models import ServerConfig, LaunchOptions
from csvm.utils.datetime_utils import timezone_utc

log = logging.getLogger(__name__)

StopCallback = Callable[[str], None]


class OutputReader(threading.Thread):
    """Pumps stdout of a server process into a console buffer."""

    def __init__(self, process: subprocess.Popen, buffer: ConsoleBuffer, server_id: str, bus) -> None:
        super().__init__(name=f"console-{server_id}", daemon=True)
        self._process = process
        self._buffer = buffer
        self._server_id = server_id
        self._bus = bus

    def run(self) -> None:
        """Read lines until the stream closes."""
        stream = self._process.stdout
        if stream is None:
            return
        try:
            for raw in iter(stream.readline, ""):
                if not raw:
                    break
                line = self._buffer.append(raw)
                self._bus.publish(
                    EventNames.CONSOLE_LINE, server_id=self._server_id, line=line.to_dict()
                )
        except (ValueError, OSError):  # stream closed during shutdown
            pass
        finally:
            try:
                stream.close()
            except Exception:  # pragma: no cover
                pass


@dataclass
class ProcessEntry:
    """Bookkeeping for one supervised process."""

    config: ServerConfig
    process: subprocess.Popen
    console: ConsoleBuffer
    started_at: datetime = field(default_factory=lambda: datetime.now(timezone_utc()))
    manual_stop: bool = False

    @property
    def pid(self) -> Optional[int]:
        """Operating system process id."""
        return self.process.pid

    @property
    def alive(self) -> bool:
        """Whether the process is still running."""
        return self.process.poll() is None

    @property
    def uptime_seconds(self) -> float:
        """Seconds since the process started."""
        return (datetime.now(timezone_utc()) - self.started_at).total_seconds()


class ServerProcess:
    """High level wrapper around a supervised CS2 process."""

    def __init__(self, entry: ProcessEntry) -> None:
        self._entry = entry

    @property
    def entry(self) -> ProcessEntry:
        """Underlying supervisor entry."""
        return self._entry

    def stop(self, grace_seconds: int = 15) -> int:
        """Stop the process gracefully, escalating to kill if required."""
        process = self._entry.process
        if process.poll() is not None:
            return process.returncode or 0
        self._entry.manual_stop = True
        try:
            os.killpg(process.pid, signal.SIGINT)
        except (ProcessLookupError, PermissionError):
            process.terminate()
        try:
            process.wait(timeout=grace_seconds)
        except subprocess.TimeoutExpired:
            log.warning("Server %s ignored SIGINT; terminating", self._entry.config.id)
            try:
                os.killpg(process.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                log.error("Server %s force killed", self._entry.config.id)
                process.kill()
                process.wait(timeout=5)
        return process.returncode or 0

    def snapshot(self) -> dict:
        """Runtime snapshot for API responses."""
        return {
            "pid": self._entry.pid,
            "alive": self._entry.alive,
            "uptime_seconds": self._entry.uptime_seconds,
            "started_at": self._entry.started_at.isoformat(),
        }


class RestartWatcher(threading.Thread):
    """Background loop that restarts crashed servers with auto-restart enabled."""

    def __init__(self, supervisor: "ProcessSupervisor", restart_callback: StopCallback, interval: int = 5) -> None:
        super().__init__(name="csvm-restart-watcher", daemon=True)
        self._supervisor = supervisor
        self._restart_callback = restart_callback
        self._interval = interval
        self._stop_event = threading.Event()

    def run(self) -> None:
        """Poll supervisor entries until stopped."""
        while not self._stop_event.wait(self._interval):
            for server_id in self._supervisor.crashed_with_auto_restart():
                log.warning("Auto restarting crashed server %s", server_id)
                try:
                    self._restart_callback(server_id)
                except Exception:  # noqa: BLE001 - never die in the watcher
                    log.exception("Auto restart failed for %s", server_id)

    def stop(self) -> None:
        """Signal the watcher loop to finish."""
        self._stop_event.set()


class ProcessSupervisor:
    """Launches, tracks and stops every managed server process."""

    def __init__(self, paths: PathResolver, bus, config: ConfigManager) -> None:
        self._paths = paths
        self._bus = bus
        self._config = config
        self._lock = threading.RLock()
        self._entries: Dict[str, ProcessEntry] = {}
        self._watcher: Optional[RestartWatcher] = None

    def start(self, config: ServerConfig, launch: LaunchOptions) -> ProcessEntry:
        """Start a new server process for ``config``."""
        with self._lock:
            if config.id in self._entries and self._entries[config.id].alive:
                raise ServerRunningError(detail=config.id)
        if not launch.binary.is_file():
            raise ServerStateError(detail=f"binary not found: {launch.binary}")
        env = os.environ.copy()
        lib_dir = launch.binary.parent
        env["LD_LIBRARY_PATH"] = os.pathsep.join(
            [str(lib_dir), env.get("LD_LIBRARY_PATH", "")]
        ).rstrip(os.pathsep)
        console = ConsoleBuffer()
        try:
            process = subprocess.Popen(
                launch.command,
                cwd=str(launch.binary.parent.parent.parent),  # game/bin/linuxsteamrt64 -> install root
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                stdin=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                start_new_session=True,
                bufsize=1,
            )
        except OSError as exc:
            raise ServerStateError(detail=f"failed to launch: {exc}") from exc
        entry = ProcessEntry(config=config, process=process, console=console)
        OutputReader(process, console, config.id, self._bus).start()
        with self._lock:
            self._entries[config.id] = entry
        log.info("Server %s started with pid %s", config.id, process.pid)
        return entry

    def entry(self, server_id: str) -> Optional[ProcessEntry]:
        """Return the live entry for ``server_id`` or None."""
        with self._lock:
            return self._entries.get(server_id)

    def is_running(self, server_id: str) -> bool:
        """Whether a process for ``server_id`` is currently alive."""
        entry = self.entry(server_id)
        return entry is not None and entry.alive

    def pid(self, server_id: str) -> Optional[int]:
        """Process id of the running server or None."""
        entry = self.entry(server_id)
        return entry.pid if entry and entry.alive else None

    def console(self, server_id: str) -> Optional[ConsoleBuffer]:
        """Console buffer of the running server (kept after exit)."""
        entry = self.entry(server_id)
        return entry.console if entry else None

    def stop(self, server_id: str, grace_seconds: int = 15) -> None:
        """Stop one supervised process; the entry is kept for console history."""
        with self._lock:
            entry = self._entries.get(server_id)
        if entry is None:
            return
        if entry.alive:
            entry.manual_stop = True
            ServerProcess(entry).stop(grace_seconds)
            self._bus.publish(EventNames.SERVER_STOPPED, server_id=server_id, pid=entry.pid)
        time.sleep(0.2)

    def start_watching(self, restart_callback: StopCallback) -> None:
        """Enable the auto restart watcher."""
        with self._lock:
            if self._watcher is None or not self._watcher.is_alive():
                self._watcher = RestartWatcher(self, restart_callback)
                self._watcher.start()

    def crashed_with_auto_restart(self) -> List[str]:
        """Ids of exited servers that should be restarted automatically."""
        with self._lock:
            return [
                server_id
                for server_id, entry in self._entries.items()
                if entry.alive is False and entry.manual_stop is False and entry.config.auto_restart
            ]

    def running_ids(self) -> List[str]:
        """Ids of all currently alive processes."""
        with self._lock:
            return [sid for sid, entry in self._entries.items() if entry.alive]

    def shutdown_all(self) -> None:
        """Stop every process and the watcher (application shutdown)."""
        if self._watcher is not None:
            self._watcher.stop()
        for server_id in self.running_ids():
            try:
                self.stop(server_id)
            except Exception:  # noqa: BLE001
                log.exception("Failed stopping %s during shutdown", server_id)

    @property
    def install_root(self) -> Path:
        """Base directory holding server installs."""
        return self._paths.servers_root
