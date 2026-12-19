"""Runtime environment preflight checks."""

from __future__ import annotations

import os
import platform
import shutil
import socket
import sys
import urllib.request
from dataclasses import dataclass
from typing import List, Optional

from csvm.exceptions import EnvironmentCheckError


@dataclass
class SystemDependency:
    """Result of one environment or dependency check."""

    name: str
    available: bool
    required: bool = True
    detail: str = ""


class EnvironmentChecker:
    """Validates Python version, disk space, network and system commands."""

    MIN_PYTHON = (3, 9)
    MIN_FREE_DISK_MB = 512

    def __init__(self, base_dir: str, port: Optional[int] = None) -> None:
        self._base_dir = base_dir
        self._port = port

    def checks(self) -> List[SystemDependency]:
        """Run every check and return the collected results."""
        results: List[SystemDependency] = []
        results.append(self.check_python())
        results.append(self.check_disk())
        results.append(self.check_write_access())
        results.append(self.check_tar())
        results.append(self.check_network())
        if self._port:
            results.append(self.check_port(self._port))
        return results

    def assert_ready(self) -> None:
        """Raise :class:`EnvironmentCheckError` when a required check fails."""
        failures = [c for c in self.checks() if c.required and not c.available]
        if failures:
            detail = "; ".join(f"{c.name}: {c.detail}" for c in failures)
            raise EnvironmentCheckError(detail=detail)

    def check_python(self) -> SystemDependency:
        """Verify the running interpreter meets the minimum version."""
        ok = sys.version_info >= self.MIN_PYTHON
        return SystemDependency(
            "python",
            ok,
            detail=f"{platform.python_version()} found, need >= {'.'.join(map(str, self.MIN_PYTHON))}",
        )

    def check_disk(self) -> SystemDependency:
        """Verify free disk space on the base directory."""
        try:
            usage = shutil.disk_usage(self._base_dir)
            free_mb = usage.free / (1024 * 1024)
            ok = free_mb >= self.MIN_FREE_DISK_MB
            return SystemDependency("disk", ok, detail=f"{int(free_mb)} MB free")
        except OSError as exc:
            return SystemDependency("disk", False, detail=str(exc))

    def check_write_access(self) -> SystemDependency:
        """Verify the base directory is writable."""
        try:
            os.makedirs(self._base_dir, exist_ok=True)
            probe = os.path.join(self._base_dir, ".csvm-write-test")
            with open(probe, "w", encoding="utf-8") as handle:
                handle.write("ok")
            os.remove(probe)
            return SystemDependency("write_access", True, detail=self._base_dir)
        except OSError as exc:
            return SystemDependency("write_access", False, detail=str(exc))

    def check_tar(self) -> SystemDependency:
        """Verify the ``tar`` utility is available (used by SteamCMD setup)."""
        found = shutil.which("tar") is not None
        return SystemDependency("tar", found, required=False, detail="tar command" if found else "tar not found")

    def check_network(self) -> SystemDependency:
        """Verify outbound HTTPS connectivity to the Steam CDN."""
        try:
            urllib.request.urlopen("https://steamcdn-a.akamaihd.net/", timeout=6)
            return SystemDependency("network", True, required=False, detail="steamcdn reachable")
        except Exception as exc:  # noqa: BLE001 - any failure means no network
            return SystemDependency("network", False, required=False, detail=str(exc)[:120])

    def check_port(self, port: int, host: str = "0.0.0.0") -> SystemDependency:
        """Verify ``port`` can be bound for the panel."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind((host, port))
            return SystemDependency(f"port {port}", True, detail="available")
        except OSError as exc:
            return SystemDependency(f"port {port}", False, detail=str(exc))
        finally:
            sock.close()
