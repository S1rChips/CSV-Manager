"""SteamCMD acquisition and command execution."""

from __future__ import annotations

import logging
import os
import pathlib
import shutil
import tarfile
import threading
from typing import Callable, List, Optional

import requests

from csvm import constants
from csvm.core.config import ConfigManager
from csvm.core.paths import PathResolver
from csvm.exceptions import DownloadError, SteamCMDError, SteamCMDNotFoundError
from csvm.utils.parsing import SteamProgressParser
from csvm.utils.process_runner import CommandRunner, StreamCallback
from csvm.utils.retry import BackoffStrategy, RetryPolicy
from csvm.version import VersionInfo

ProgressCallback = Callable[[float, str], None]
ErrorCallback = Callable[[str, str], None]

log = logging.getLogger(__name__)


class SteamDownloadSession:
    """Downloads the SteamCMD distribution archive with retries."""

    def __init__(self, destination: pathlib.Path) -> None:
        self._destination = destination
        self._retry = RetryPolicy(attempts=3, backoff=BackoffStrategy(base=1.0))

    def fetch(self) -> None:
        """Download and extract SteamCMD into ``destination``."""
        archive = self._destination / "steamcmd.tar.gz"
        self._retry.execute(lambda: self._download(archive), description="SteamCMD download")
        try:
            with tarfile.open(archive, "r:gz") as tar:
                tar.extractall(self._destination)  # noqa: S202 - fixed trusted archive
            binary = self._destination / constants.STEAMCMD_BINARY
            if not binary.exists():
                raise SteamCMDError(detail="archive did not contain the steamcmd binary")
            os.chmod(binary, 0o755)
        except (tarfile.TarError, OSError) as exc:
            raise SteamCMDError(detail=f"extract failed: {exc}") from exc
        finally:
            archive.unlink(missing_ok=True)

    def _download(self, archive: pathlib.Path) -> None:
        try:
            with requests.get(
                constants.STEAMCMD_URL,
                stream=True,
                timeout=(10, 60),
                headers={"User-Agent": VersionInfo.user_agent()},
            ) as response:
                response.raise_for_status()
                archive.parent.mkdir(parents=True, exist_ok=True)
                with open(archive, "wb") as handle:
                    for chunk in response.iter_content(chunk_size=64 * 1024):
                        if chunk:
                            handle.write(chunk)
        except requests.RequestException as exc:
            raise DownloadError(detail=str(exc)) from exc


class SteamCMDManager:
    """Ensures SteamCMD exists and runs app installs and updates."""

    def __init__(self, paths: PathResolver, config: ConfigManager) -> None:
        self._paths = paths
        self._config = config
        self._runner = CommandRunner(logging.getLogger("csvm.steamcmd"))
        self._progress_parser = SteamProgressParser()
        self._lock = threading.Lock()
        self._ensured = False

    @property
    def binary(self) -> pathlib.Path:
        """Resolved SteamCMD binary path (system or managed)."""
        system = shutil.which(constants.STEAMCMD_BINARY)
        if system:
            return pathlib.Path(system)
        return self._paths.steamcmd_binary

    @property
    def available(self) -> bool:
        """Whether a SteamCMD binary currently exists."""
        return bool(shutil.which(constants.STEAMCMD_BINARY)) or self._paths.steamcmd_binary.exists()

    def ensure(self) -> pathlib.Path:
        """Guarantee SteamCMD is installed, downloading it when required."""
        with self._lock:
            if self.available:
                self._ensured = True
                return self.binary
            log.info("Downloading SteamCMD into %s", self._paths.steamcmd_dir)
            self._paths.steamcmd_dir.mkdir(parents=True, exist_ok=True)
            SteamDownloadSession(self._paths.steamcmd_dir).fetch()
            self._ensured = True
            return self.binary

    def build_install_command(
        self,
        install_dir: pathlib.Path,
        app_id: int,
        *,
        validate: bool = False,
    ) -> List[str]:
        """Compose the SteamCMD argument list for one app install."""
        command = [
            str(self.ensure()),
            "+@NoPromptForPassword", "1",
            "+@ShutdownOnFailedCommand", "1",
            "+force_install_dir", str(install_dir),
            "+login", "anonymous",
            "+app_update", str(app_id),
        ]
        if validate:
            command.append("validate")
        command.append("+quit")
        return command

    def run_install(
        self,
        install_dir: pathlib.Path,
        app_id: int,
        *,
        validate: bool = False,
        progress_cb: Optional[ProgressCallback] = None,
        error_cb: Optional[ErrorCallback] = None,
        timeout: Optional[int] = None,
    ) -> None:
        """Execute a SteamCMD install/update and stream progress.

        Raises :class:`SteamCMDError` when the process exits non-zero or a fatal
        output marker is detected.
        """
        command = self.build_install_command(install_dir, app_id, validate=validate)
        parser = SteamProgressParser()
        fatal_code: Optional[str] = None
        effective_timeout = timeout or int(self._config.get("advanced.install_timeout", 7200))

        def on_line(line: str) -> None:
            nonlocal fatal_code
            if progress_cb is not None:
                sample = parser.parse(line)
                if sample:
                    progress_cb(sample.percent, sample.stage)
            code = parser.is_error_line(line)
            if code and fatal_code is None:
                fatal_code = code
            if error_cb is not None:
                error_cb("output", line)

        result = self._runner.run(
            command,
            cwd=str(self._paths.steamcmd_dir),
            timeout=effective_timeout,
            stream_callback=on_line,
            error_message="SteamCMD execution failed",
        )
        if fatal_code:
            raise SteamCMDError(detail=f"fatal marker '{fatal_code}' in output")
        if not result.ok:
            raise SteamCMDError(detail=f"exit code {result.exit_code}: {result.combined_tail[:400]}")

    def validate_binary(self) -> None:
        """Raise :class:`SteamCMDNotFoundError` when SteamCMD is missing."""
        if not self.available:
            raise SteamCMDNotFoundError(detail=f"expected at {self.binary}")
