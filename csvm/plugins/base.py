"""Plugin base class, context and runtime API."""

from __future__ import annotations

import json
import logging
import pathlib
from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, Callable, Optional

from csvm.exceptions import PluginAPIError

if TYPE_CHECKING:  # pragma: no cover
    from csvm.core.events import EventBus
    from csvm.plugins.metadata import PluginMetadata


class PluginContext:
    """Everything a plugin may legitimately touch at runtime."""

    def __init__(
        self,
        plugin_name: str,
        data_dir: pathlib.Path,
        bus: "EventBus",
        api: "PluginAPI",
    ) -> None:
        self.plugin_name = plugin_name
        self.data_dir = data_dir
        self.bus = bus
        self.api = api
        self.logger = logging.getLogger(f"csvm.plugin.{plugin_name}")

    def storage_path(self, filename: str) -> pathlib.Path:
        """Path of a data file inside the plugin data directory."""
        self.data_dir.mkdir(parents=True, exist_ok=True)
        if "/" in filename or ".." in filename:
            raise PluginAPIError(detail="filename must be a plain name")
        return self.data_dir / filename

    def read_storage(self, filename: str, default: Optional[dict] = None) -> dict:
        """Read a JSON data file stored by this plugin."""
        path = self.storage_path(filename)
        if not path.exists():
            return default or {}
        try:
            return json.loads(path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError) as exc:
            raise PluginAPIError(detail=str(exc)) from exc

    def write_storage(self, filename: str, data: dict) -> None:
        """Persist JSON data for this plugin."""
        path = self.storage_path(filename)
        try:
            path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        except OSError as exc:
            raise PluginAPIError(detail=str(exc)) from exc


class Plugin(ABC):
    """Abstract base class every CSV Manager plugin must extend.

    A plugin module exports a subclass of :class:`Plugin`; the loader
    instantiates it and calls :meth:`on_load` with a :class:`PluginContext`.
    """

    @abstractmethod
    def metadata(self) -> "PluginMetadata":
        """Return the plugin metadata record."""

    @abstractmethod
    def on_load(self, context: PluginContext) -> None:
        """Called once after instantiation; register events here."""

    def on_unload(self) -> None:
        """Optional hook invoked before the plugin is disabled or removed."""
