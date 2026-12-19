"""Server installation with live progress tracking."""

from __future__ import annotations

import logging
import threading
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Callable, Dict, List, Optional

from csvm import constants
from csvm.core.config import ConfigManager
from csvm.core.events import EventNames
from csvm.core.paths import PathResolver
from csvm.steam.steamcmd import SteamCMDManager
from csvm.utils.datetime_utils import timezone_utc

log = logging.getLogger(__name__)


class InstallStage(Enum):
    """Lifecycle stages of one installation job."""

    PENDING = "pending"
    PREPARING = "preparing"
    DOWNLOADING = "downloading"
    VALIDATING = "validating"
    FINISHING = "finishing"
    DONE = "done"
    FAILED = "failed"

    @property
    def finished(self) -> bool:
        """Whether this stage ends the job."""
        return self in (InstallStage.DONE, InstallStage.FAILED)


@dataclass
class InstallProgress:
    """Observable state of one installation job."""

    job_id: str
    server_id: str
    stage: InstallStage = InstallStage.PENDING
    percent: float = 0.0
    message: str = ""
    validate: bool = True
    started_at: str = field(default_factory=lambda: datetime.now(timezone_utc()).isoformat())
    finished_at: str = ""
    error: str = ""

    def to_dict(self) -> dict:
        """Serialise the progress for the panel API."""
        return {
            "job_id": self.job_id,
            "server_id": self.server_id,
            "stage": self.stage.value,
            "percent": round(self.percent, 1),
            "message": self.message,
            "validate": self.validate,
            "started_at": self.started_at,
            "finished_at": self.finished_at,
            "error": self.error,
            "finished": self.stage.finished,
        }


class InstallJobTracker:
    """Thread safe registry of running and recent installation jobs."""

    def __init__(self, history_limit: int = 50) -> None:
        self._lock = threading.RLock()
        self._jobs: Dict[str, InstallProgress] = {}
        self._history_limit = history_limit

    def create(self, server_id: str, validate: bool) -> InstallProgress:
        """Create and register a new job for ``server_id``."""
        job = InstallProgress(job_id=uuid.uuid4().hex[:12], server_id=server_id, validate=validate)
        with self._lock:
            self._jobs[job.job_id] = job
        return job

    def get(self, job_id: str) -> Optional[InstallProgress]:
        """Return a job by id or None."""
        with self._lock:
            return self._jobs.get(job_id)

    def all(self, limit: int = 20) -> List[InstallProgress]:
        """Return the most recent jobs, running jobs first."""
        with self._lock:
            jobs = sorted(self._jobs.values(), key=lambda j: j.started_at, reverse=True)
        running = [j for j in jobs if not j.stage.finished]
        done = [j for j in jobs if j.stage.finished]
        return (running + done)[:limit]

    def prune(self) -> None:
        """Keep only the most recent finished jobs."""
        with self._lock:
            finished = [j for j in self._jobs.values() if j.stage.finished]
            finished.sort(key=lambda j: j.started_at, reverse=True)
            for job in finished[self._history_limit:]:
                self._jobs.pop(job.job_id, None)


class ServerInstaller:
    """Runs full CS2 installations with progress reporting."""

    def __init__(
        self,
        steamcmd: SteamCMDManager,
        paths: PathResolver,
        config: ConfigManager,
        bus,
    ) -> None:
        self._steamcmd = steamcmd
        self._paths = paths
        self._config = config
        self._bus = bus
        self.jobs = InstallJobTracker()

    def install(
        self,
        server_id: str,
        *,
        validate: bool = True,
        progress_cb: Optional[Callable[[InstallProgress], None]] = None,
        job: Optional[InstallProgress] = None,
    ) -> InstallProgress:
        """Install the CS2 dedicated server files for ``server_id``.

        This call blocks until SteamCMD finishes; use :meth:`install_async` for
        background execution from the panel.
        """
        install_dir = self._paths.server_dir(server_id)
        install_dir.mkdir(parents=True, exist_ok=True)
        if job is None:
            job = self.jobs.create(server_id, validate)

        def emit(stage: InstallStage, percent: float, message: str = "") -> None:
            job.stage = stage
            job.percent = percent
            job.message = message
            if progress_cb is not None:
                try:
                    progress_cb(job)
                except Exception:  # observers must not break installs
                    log.exception("Install progress observer failed")

        self._bus.publish(EventNames.INSTALL_STARTED, server_id=server_id, job_id=job.job_id)
        emit(InstallStage.PREPARING, 0.0)
        try:
            self._steamcmd.run_install(
                install_dir,
                constants.CS2_APP_ID,
                validate=validate,
                progress_cb=lambda percent, stage: emit(
                    InstallStage.DOWNLOADING if stage != "validating" else InstallStage.VALIDATING,
                    percent,
                    stage,
                ),
            )
            emit(InstallStage.FINISHING, 99.0)
            emit(InstallStage.DONE, 100.0)
            self._bus.publish(EventNames.INSTALL_FINISHED, server_id=server_id, job_id=job.job_id)
        except Exception as exc:
            job.stage = InstallStage.FAILED
            job.error = str(exc)
            job.percent = 0.0
            self._bus.publish(EventNames.INSTALL_FAILED, server_id=server_id, error=str(exc))
            log.exception("Install failed for server %s", server_id)
        job.finished_at = datetime.now(timezone_utc()).isoformat()
        self.jobs.prune()
        return job

    def install_async(
        self,
        server_id: str,
        *,
        validate: bool = True,
        progress_cb: Optional[Callable[[InstallProgress], None]] = None,
    ) -> InstallProgress:
        """Start an installation in a daemon thread and return its job."""
        job = self.jobs.create(server_id, validate)
        thread = threading.Thread(
            target=self.install,
            args=(server_id,),
            kwargs={"validate": validate, "progress_cb": progress_cb, "job": job},
            name=f"install-{server_id}",
            daemon=True,
        )
        thread.start()
        return job
