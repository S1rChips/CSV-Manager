"""systemd integration: unit file generation and service control."""

from __future__ import annotations

import logging
import os
import pathlib
import shlex

from csvm import constants
from csvm.core.config import ConfigManager
from csvm.core.paths import PathResolver
from csvm.exceptions import SystemdError
from csvm.utils.process_runner import CommandRunner

log = logging.getLogger(__name__)

SYSTEMD_UNIT_DIR = pathlib.Path("/etc/systemd/system")


class UnitFileWriter:
    """Renders systemd unit files for the panel and CS2 servers."""

    @staticmethod
    def panel_unit(
        *,
        service_name: str,
        python_bin: str,
        app_dir: pathlib.Path,
        base_dir: pathlib.Path,
        port: int,
        user: str = "root",
    ) -> str:
        """Render the panel service unit."""
        return "\n".join(
            [
                "[Unit]",
                f"Description={constants.APP_NAME} web panel",
                "After=network.target",
                "",
                "[Service]",
                f"Type=simple",
                f"User={user}",
                f"WorkingDirectory={app_dir}",
                f"Environment=CSVM_HOME={base_dir}",
                f"Environment=PYTHONUNBUFFERED=1",
                f"ExecStart={shlex.quote(python_bin)} {shlex.quote(str(app_dir / 'run.py'))} serve --host 0.0.0.0 --port {port}",
                "Restart=always",
                "RestartSec=5",
                "",
                "[Install]",
                "WantedBy=multi-user.target",
                "",
            ]
        )

    @staticmethod
    def server_unit(
        *,
        service_name: str,
        server_id: str,
        install_dir: pathlib.Path,
        launch_command: str,
        user: str = "root",
    ) -> str:
        """Render a CS2 server unit."""
        return "\n".join(
            [
                "[Unit]",
                f"Description={constants.APP_NAME} CS2 server {server_id}",
                "After=network.target",
                "",
                "[Service]",
                "Type=simple",
                f"User={user}",
                f"WorkingDirectory={install_dir}",
                f"Environment=LD_LIBRARY_PATH={install_dir / 'game' / 'bin' / 'linuxsteamrt64'}",
                f"ExecStart={launch_command}",
                "Restart=on-failure",
                "RestartSec=10",
                "",
                "[Install]",
                "WantedBy=multi-user.target",
                "",
            ]
        )


class SystemdServiceManager:
    """Writes unit files and controls services through ``systemctl``."""

    def __init__(self, paths: PathResolver, config: ConfigManager) -> None:
        self._paths = paths
        self._config = config
        self._runner = CommandRunner(logging.getLogger("csvm.systemd"))

    @property
    def available(self) -> bool:
        """Whether systemd is present on this host."""
        return pathlib.Path("/run/systemd/system").exists() or pathlib.Path("/bin/systemctl").exists()

    @property
    def is_root(self) -> bool:
        """Whether the process may write unit files (root)."""
        return hasattr(os, "geteuid") and os.geteuid() == 0

    # -- unit files ------------------------------------------------------------

    def install_panel_unit(self, python_bin: str, app_dir: pathlib.Path) -> str:
        """Write and enable the panel unit; returns the unit name."""
        self._require_ready()
        panel = self._config.panel
        unit = UnitFileWriter.panel_unit(
            service_name=constants.PANEL_SERVICE_NAME,
            python_bin=python_bin,
            app_dir=app_dir,
            base_dir=self._paths.base_dir,
            port=panel.port,
        )
        self._write_unit(f"{constants.PANEL_SERVICE_NAME}.service", unit)
        self.daemon_reload()
        self.enable(constants.PANEL_SERVICE_NAME)
        return constants.PANEL_SERVICE_NAME

    def install_server_unit(self, server_id: str, launch_command: str) -> str:
        """Write and enable a unit for one CS2 server."""
        self._require_ready()
        name = f"{constants.SERVER_SERVICE_PREFIX}-{server_id}"
        install_dir = self._paths.server_dir(server_id)
        unit = UnitFileWriter.server_unit(
            service_name=name,
            server_id=server_id,
            install_dir=install_dir,
            launch_command=launch_command,
        )
        self._write_unit(f"{name}.service", unit)
        self.daemon_reload()
        self.enable(name)
        return name

    def remove_unit(self, service_name: str) -> None:
        """Stop, disable and delete a unit file."""
        self._require_ready()
        unit_path = SYSTEMD_UNIT_DIR / f"{service_name}.service"
        self.stop(service_name)
        self.disable(service_name)
        try:
            unit_path.unlink()
        except FileNotFoundError:
            pass
        except OSError as exc:
            raise SystemdError(detail=str(exc)) from exc
        self.daemon_reload()

    def _write_unit(self, filename: str, content: str) -> None:
        if not self.is_root:
            raise SystemdError(detail="root privileges are required to write unit files")
        try:
            SYSTEMD_UNIT_DIR.mkdir(parents=True, exist_ok=True)
            (SYSTEMD_UNIT_DIR / filename).write_text(content, encoding="utf-8")
        except OSError as exc:
            raise SystemdError(detail=str(exc)) from exc
        log.info("Wrote systemd unit %s", filename)

    # -- service control -------------------------------------------------------------

    def _require_ready(self) -> None:
        if not self.available:
            raise SystemdError(detail="systemd is not available on this host")

    def daemon_reload(self) -> None:
        """Run ``systemctl daemon-reload``."""
        self._require_ready()
        result = self._runner.run_simple(["systemctl", "daemon-reload"])
        if not result.ok:
            raise SystemdError(detail=result.combined_tail)

    def enable(self, service: str) -> None:
        """Enable a service at boot."""
        self._require_ready()
        result = self._runner.run_simple(["systemctl", "enable", f"{service}.service"])
        if not result.ok:
            raise SystemdError(detail=result.combined_tail)

    def disable(self, service: str) -> None:
        """Disable a service at boot."""
        self._require_ready()
        result = self._runner.run_simple(["systemctl", "disable", f"{service}.service"])
        if not result.ok and "does not exist" not in result.combined_tail.lower():
            raise SystemdError(detail=result.combined_tail)

    def start(self, service: str) -> None:
        """Start a service."""
        self._require_ready()
        result = self._runner.run_simple(["systemctl", "start", f"{service}.service"])
        if not result.ok:
            raise SystemdError(detail=result.combined_tail)

    def stop(self, service: str) -> None:
        """Stop a service; a missing unit is tolerated."""
        self._require_ready()
        result = self._runner.run_simple(["systemctl", "stop", f"{service}.service"])
        if not result.ok and "does not exist" not in result.combined_tail.lower():
            raise SystemdError(detail=result.combined_tail)

    def restart(self, service: str) -> None:
        """Restart a service."""
        self._require_ready()
        result = self._runner.run_simple(["systemctl", "restart", f"{service}.service"])
        if not result.ok:
            raise SystemdError(detail=result.combined_tail)

    def is_active(self, service: str) -> bool:
        """Whether the unit is currently active."""
        if not self.available:
            return False
        result = self._runner.run_simple(["systemctl", "is-active", f"{service}.service"])
        return result.stdout.strip() == "active"

    def status_text(self, service: str) -> str:
        """Raw ``systemctl status`` output for display."""
        if not self.available:
            return "systemd unavailable"
        result = self._runner.run_simple(["systemctl", "status", f"{service}.service", "--no-pager", "-l"])
        return result.stdout.strip() or result.stderr.strip() or "no status output"
