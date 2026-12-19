"""Stable runtime API exposed to plugins."""

from __future__ import annotations

import json
import logging
import pathlib
from typing import TYPE_CHECKING, Callable, Optional

from csvm.exceptions import PluginAPIError

if TYPE_CHECKING:  # pragma: no cover
    from csvm.core.events import EventBus


class PluginAPI:
    """The integration surface plugins receive through their context.

    Plugins deliberately do not get the full :class:`Application`; they can
    subscribe to events, log through a namespaced logger and persist JSON
    data inside their own data directory.
    """

    def __init__(self, bus: "EventBus", base_dir: pathlib.Path) -> None:
        self._bus = bus
        self._base = pathlib.Path(base_dir)

    def subscribe(self, event_name: str, handler: Callable) -> None:
        """Subscribe ``handler`` to an application event."""
        self._bus.subscribe(event_name, handler)

    def unsubscribe(self, event_name: str, handler: Callable) -> None:
        """Remove a previous event subscription."""
        self._bus.unsubscribe(event_name, handler)

    def base_dir(self) -> pathlib.Path:
        """Application base directory (plugins should treat it read-only)."""
        return self._base

    def read_json(self, path: pathlib.Path, default: Optional[dict] = None) -> dict:
        """Read a JSON document with a safe fallback."""
        try:
            return json.loads(pathlib.Path(path).read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            return default if default is not None else {}

    def write_json(self, path: pathlib.Path, data: dict) -> None:
        """Write a JSON document atomically."""
        path = pathlib.Path(path)
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        try:
            tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(path)
        except OSError as exc:
            raise PluginAPIError(detail=str(exc)) from exc

    def logger(self, plugin_name: str) -> logging.Logger:
        """Namespaced logger for one plugin."""
        return logging.getLogger(f"csvm.plugin.{plugin_name}")
