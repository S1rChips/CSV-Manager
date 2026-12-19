"""Registry of installed plugins with enable/disable persistence."""

from __future__ import annotations

import json
import logging
import pathlib
import threading
from typing import Dict, List

from csvm.core.events import EventNames
from csvm.core.paths import PathResolver
from csvm.exceptions import PluginNotFoundError
from csvm.plugins.api import PluginAPI
from csvm.plugins.base import Plugin, PluginContext
from csvm.plugins.loader import LoadedPlugin, PluginLoader
from csvm.plugins.metadata import PluginMetadata

log = logging.getLogger(__name__)


class PluginRegistry:
    """Loads, tracks and toggles plugins installed under ``plugins/``."""

    def __init__(self, paths: PathResolver, bus) -> None:
        self._paths = paths
        self._bus = bus
        self._loader = PluginLoader()
        self._api = PluginAPI(bus, paths.base_dir)
        self._lock = threading.RLock()
        self._loaded: Dict[str, LoadedPlugin] = {}
        self.load_state_file()
        self.load_all()

    # -- state persistence -------------------------------------------------------

    @property
    def _state_file(self) -> pathlib.Path:
        return self._paths.plugin_registry_file

    def load_state_file(self) -> None:
        """Read the persisted enable/disable state mapping."""
        if not self._state_file.exists():
            self._enabled: Dict[str, bool] = {}
            return
        try:
            raw = json.loads(self._state_file.read_text(encoding="utf-8"))
            self._enabled = {str(k): bool(v) for k, v in raw.get("plugins", {}).items()}
        except (json.JSONDecodeError, OSError):
            log.error("Corrupt plugin registry file %s", self._state_file)
            self._enabled = {}

    def save_state_file(self) -> None:
        """Persist the enable/disable state mapping."""
        self._state_file.parent.mkdir(parents=True, exist_ok=True)
        payload = {"plugins": self._enabled}
        tmp = self._state_file.with_suffix(".tmp")
        tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        tmp.replace(self._state_file)

    # -- loading -------------------------------------------------------------------

    def load_all(self) -> None:
        """Discover and load every enabled plugin on disk."""
        with self._lock:
            self._loaded.clear()
            for path in self._loader.discover(self._paths.plugins_root):
                probe = self._probe_metadata(path)
                if probe is None:
                    continue
                name = probe.name
                if not self._enabled.get(name, True):
                    log.info("Plugin %s is disabled; skipping", name)
                    continue
                try:
                    self._start(path, probe)
                except Exception:  # noqa: BLE001 - one bad plugin must not kill boot
                    log.exception("Failed to load plugin %s", name)

    def _probe_metadata(self, path: pathlib.Path) -> PluginMetadata | None:
        """Best effort metadata read without starting the plugin."""
        try:
            loaded = self._loader.load_path(path)
            return loaded.metadata
        except Exception:
            log.exception("Plugin at %s has invalid metadata", path)
            return None

    def _start(self, path: pathlib.Path, metadata: PluginMetadata) -> LoadedPlugin:
        """Instantiate, contextualise and run ``on_load`` for a plugin."""
        loaded = self._loader.load_path(path)
        data_dir = self._paths.base_dir / "plugin-data" / metadata.name
        context = PluginContext(metadata.name, data_dir, self._bus, self._api)
        loaded.instance.on_load(context)
        self._loaded[metadata.name] = loaded
        log.info("Loaded plugin %s %s", metadata.name, metadata.version)
        return loaded

    def reload(self) -> None:
        """Reload every plugin from disk."""
        self.load_state_file()
        self.load_all()

    # -- queries ---------------------------------------------------------------------

    def list(self) -> List[dict]:
        """Serialised view of all installed plugins."""
        result: List[dict] = []
        with self._lock:
            for name, loaded in sorted(self._loaded.items()):
                result.append(
                    {
                        **loaded.metadata.to_dict(),
                        "enabled": True,
                        "source": loaded.source,
                    }
                )
            disabled = [n for n, ok in self._enabled.items() if not ok and n not in self._loaded]
        for name in disabled:
            result.append(
                {
                    "name": name,
                    "version": "-",
                    "author": "",
                    "description_en": "",
                    "description_fa": "",
                    "homepage": "",
                    "enabled": False,
                    "source": "",
                }
            )
        return result

    def installed_names(self) -> List[str]:
        """Names of all known plugins (enabled and disabled)."""
        with self._lock:
            names = set(self._loaded.keys()) | set(self._enabled.keys())
        return sorted(names)

    def metadata_of(self, name: str) -> PluginMetadata:
        """Metadata of one loaded plugin; raises when unknown."""
        with self._lock:
            loaded = self._loaded.get(name)
        if loaded is None:
            raise PluginNotFoundError(detail=name)
        return loaded.metadata

    # -- lifecycle ----------------------------------------------------------------------

    def unload(self, name: str) -> None:
        """Run ``on_unload`` and drop the plugin from the runtime."""
        with self._lock:
            loaded = self._loaded.pop(name, None)
        if loaded is not None:
            try:
                loaded.instance.on_unload()
            except Exception:  # noqa: BLE001
                log.exception("on_unload failed for %s", name)
            log.info("Unloaded plugin %s", name)

    def enable(self, name: str) -> None:
        """Enable and start a plugin."""
        self._enabled[name] = True
        self.save_state_file()
        path = self._resolve_plugin_path(name)
        if path is not None:
            metadata = self._probe_metadata(path) or PluginMetadata(name=name, version="0")
            self._start(path, metadata)
            self._bus.publish(EventNames.PLUGIN_INSTALLED, plugin=name)

    def disable(self, name: str) -> None:
        """Stop and disable a plugin (files stay on disk)."""
        self.unload(name)
        self._enabled[name] = False
        self.save_state_file()
        self._bus.publish(EventNames.PLUGIN_REMOVED, plugin=name)

    def forget(self, name: str) -> None:
        """Drop all state for a plugin that has been removed from disk."""
        self.unload(name)
        self._enabled.pop(name, None)
        self.save_state_file()

    def _resolve_plugin_path(self, name: str) -> pathlib.Path | None:
        """Find the on-disk layout of an installed plugin by name."""
        root = self._paths.plugins_root
        candidate_file = root / f"{name}.py"
        candidate_dir = root / name
        if candidate_file.is_file():
            return candidate_file
        if candidate_dir.is_dir() and ((candidate_dir / "plugin.py").exists() or (candidate_dir / "__init__.py").exists()):
            return candidate_dir
        return None
