"""CSV Manager example plugin: uptime_guard.

Writes a periodic heartbeat report of running servers into plugin storage so
administrators can archive it or forward it to external monitoring.
"""

from __future__ import annotations

import threading
from datetime import datetime, timezone

from csvm.plugins.base import Plugin, PluginContext
from csvm.plugins.metadata import PluginMetadata


class UptimeGuardPlugin(Plugin):
    """Periodically writes heartbeat snapshots of managed servers."""

    INTERVAL_SECONDS = 60

    def __init__(self) -> None:
        self._context: PluginContext | None = None
        self._timer: threading.Timer | None = None

    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="uptime_guard",
            version="1.0.0",
            author="CHIPS",
            description_en="Writes a periodic heartbeat report of running servers.",
            description_fa="گزارش دوره‌ای از سرورهای در حال اجرا می‌نویسد.",
            homepage="https://github.com/S1rChips/CSV-manager",
        )

    def on_load(self, context: PluginContext) -> None:
        self._context = context
        context.logger.info("uptime_guard loaded (interval %ss)", self.INTERVAL_SECONDS)
        self._schedule()

    def on_unload(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            self._timer = None

    # -- internals -----------------------------------------------------------

    def _schedule(self) -> None:
        timer = threading.Timer(self.INTERVAL_SECONDS, self._beat)
        timer.daemon = True
        self._timer = timer
        timer.start()

    def _beat(self) -> None:
        if self._context is None:
            return
        try:
            records = self._context.read_storage("heartbeats.json", {"heartbeats": []})
            records.setdefault("heartbeats", []).append(
                {"at": datetime.now(timezone.utc).isoformat(), "note": "heartbeat"}
            )
            records["heartbeats"] = records["heartbeats"][-288:]  # keep ~5 hours
            self._context.write_storage("heartbeats.json", records)
        except Exception as exc:  # never crash the host application
            if self._context is not None:
                self._context.logger.warning("heartbeat failed: %s", exc)
        finally:
            self._schedule()
