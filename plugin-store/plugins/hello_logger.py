"""CSV Manager example plugin: hello_logger.

Records server lifecycle events into a JSON log file inside the plugin data
directory. Demonstrates the plugin API: metadata, event subscription and
persistent storage.
"""

from __future__ import annotations

from datetime import datetime, timezone

from csvm.plugins.base import Plugin, PluginContext
from csvm.plugins.metadata import PluginMetadata


class HelloLoggerPlugin(Plugin):
    """Logs server.started and server.stopped events to plugin storage."""

    def __init__(self) -> None:
        self._context: PluginContext | None = None
        self._records: dict = {"events": []}

    def metadata(self) -> PluginMetadata:
        return PluginMetadata(
            name="hello_logger",
            version="1.0.0",
            author="CHIPS",
            description_en="Records server start and stop events into a JSON log file.",
            description_fa="رویدادهای اجرا و توقف سرور را در یک فایل JSON ثبت می‌کند.",
            homepage="https://github.com/S1rChips/CSV-manager",
        )

    def on_load(self, context: PluginContext) -> None:
        self._context = context
        self._records = context.read_storage("events.json", {"events": []})
        context.api.subscribe("server.started", self._on_started)
        context.api.subscribe("server.stopped", self._on_stopped)
        context.logger.info("hello_logger loaded and listening for server events")

    def on_unload(self) -> None:
        if self._context is not None:
            self._context.api.unsubscribe("server.started", self._on_started)
            self._context.api.unsubscribe("server.stopped", self._on_stopped)

    # -- internals -----------------------------------------------------------

    def _record(self, kind: str, payload: dict) -> None:
        if self._context is None:
            return
        self._records.setdefault("events", []).append(
            {
                "kind": kind,
                "at": datetime.now(timezone.utc).isoformat(),
                "server_id": payload.get("server_id", ""),
                "pid": payload.get("pid"),
            }
        )
        self._records["events"] = self._records["events"][-500:]
        self._context.write_storage("events.json", self._records)
        self._context.logger.info("recorded %s event: %s", kind, payload.get("server_id"))

    def _on_started(self, event) -> None:
        self._record("started", event.payload)

    def _on_stopped(self, event) -> None:
        self._record("stopped", event.payload)
