"""Host system information collection."""

from __future__ import annotations

import platform
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Optional


@dataclass
class SystemSnapshot:
    """One point in time view of host resources."""

    os_name: str = ""
    kernel: str = ""
    python_version: str = ""
    cpu_cores: int = 0
    memory_total_mb: int = 0
    memory_used_mb: int = 0
    disk_total_gb: float = 0.0
    disk_free_gb: float = 0.0
    uptime_seconds: float = 0.0
    load_1: float = 0.0

    def to_dict(self) -> dict:
        """Serialise the snapshot for API responses."""
        return {
            "os": self.os_name,
            "kernel": self.kernel,
            "python": self.python_version,
            "cpu_cores": self.cpu_cores,
            "memory_total_mb": self.memory_total_mb,
            "memory_used_mb": self.memory_used_mb,
            "memory_percent": self.memory_percent,
            "disk_total_gb": round(self.disk_total_gb, 1),
            "disk_free_gb": round(self.disk_free_gb, 1),
            "disk_percent": self.disk_percent,
            "uptime_seconds": self.uptime_seconds,
            "load_1": self.load_1,
        }

    @property
    def memory_percent(self) -> float:
        """Memory utilisation in percent."""
        if not self.memory_total_mb:
            return 0.0
        return round(100 * self.memory_used_mb / self.memory_total_mb, 1)

    @property
    def disk_percent(self) -> float:
        """Disk utilisation in percent."""
        total = self.disk_free_gb + self.disk_total_gb
        if not total:
            return 0.0
        used = self.disk_total_gb
        return round(100 * (self.disk_total_gb - self.disk_free_gb) / max(self.disk_total_gb, 0.001), 1)


class SystemInfoCollector:
    """Reads host metrics from ``/proc`` and ``shutil``."""

    def __init__(self, base_dir: Path) -> None:
        self._base = Path(base_dir)

    def snapshot(self) -> SystemSnapshot:
        """Collect a full snapshot of host information."""
        snap = SystemSnapshot(
            os_name=f"{platform.system()} {platform.release()}".strip(),
            kernel=platform.release(),
            python_version=platform.python_version(),
            cpu_cores=self.cpu_count(),
            load_1=self.load_average(),
            uptime_seconds=self.uptime_seconds(),
        )
        self._fill_memory(snap)
        self._fill_disk(snap)
        if not snap.os_name.startswith("Linux"):
            snap.os_name = f"{platform.system()} {platform.machine()}"
        return snap

    @staticmethod
    def cpu_count() -> int:
        """Logical CPU core count."""
        try:
            return os_cpu()
        except Exception:
            return 1

    @staticmethod
    def load_average() -> float:
        """One minute load average (0 on platforms without it)."""
        try:
            return round(os_loadavg()[0], 2)
        except Exception:
            return 0.0

    @staticmethod
    def uptime_seconds() -> float:
        """Host uptime in seconds parsed from ``/proc/uptime``."""
        try:
            with open("/proc/uptime", "r", encoding="utf-8") as handle:
                return float(handle.read().split()[0])
        except (OSError, ValueError, IndexError):
            return 0.0

    def _fill_memory(self, snap: SystemSnapshot) -> None:
        total = used = 0
        try:
            with open("/proc/meminfo", "r", encoding="utf-8") as handle:
                values = {}
                for line in handle:
                    key, _, rest = line.partition(":")
                    parts = rest.split()
                    if parts:
                        values[key.strip()] = int(parts[0])
            total = values.get("MemTotal", 0)
            available = values.get("MemAvailable", values.get("MemFree", 0))
            used = max(0, total - available)
        except (OSError, ValueError):
            pass
        snap.memory_total_mb = total // 1024
        snap.memory_used_mb = used // 1024

    def _fill_disk(self, snap: SystemSnapshot) -> None:
        try:
            usage = shutil.disk_usage(self._base)
            snap.disk_total_gb = usage.total / (1024 ** 3)
            snap.disk_free_gb = usage.free / (1024 ** 3)
        except OSError:
            pass


def os_cpu() -> int:
    """Indirection so tests can monkeypatch cleanly."""
    import os

    return os.cpu_count() or 1


def os_loadavg():
    """Indirection for os.getloadavg (may raise on unsupported platforms)."""
    import os

    return os.getloadavg()
