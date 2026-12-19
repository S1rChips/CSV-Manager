"""Dynamic loading of plugin modules."""

from __future__ import annotations

import importlib.util
import logging
import pathlib
import sys
import uuid
from typing import List, Optional, Tuple

from csvm.exceptions import PluginLoadError
from csvm.plugins.base import Plugin
from csvm.plugins.metadata import PluginMetadata

log = logging.getLogger(__name__)


class LoadedPlugin:
    """Runtime record of one loaded plugin instance."""

    def __init__(self, instance: Plugin, metadata: PluginMetadata, source: str) -> None:
        self.instance = instance
        self.metadata = metadata
        self.source = source


class PluginLoader:
    """Imports plugin files and packages and finds the Plugin subclass."""

    def load_single_file(self, path: pathlib.Path) -> Tuple[Plugin, PluginMetadata]:
        """Load a ``*.py`` plugin file and return (instance, metadata)."""
        if not path.is_file():
            raise PluginLoadError(detail=f"missing plugin file: {path}")
        module_name = f"csvm_plugin_{uuid.uuid4().hex[:10]}"
        spec = importlib.util.spec_from_file_location(module_name, path)
        if spec is None or spec.loader is None:
            raise PluginLoadError(detail=f"cannot import {path}")
        module = importlib.util.module_from_spec(spec)
        try:
            sys.modules[module_name] = module
            spec.loader.exec_module(module)
        except Exception as exc:
            sys.modules.pop(module_name, None)
            raise PluginLoadError(detail=f"{path.name}: {exc}") from exc
        return self._materialise(module, str(path))

    def load_package(self, directory: pathlib.Path) -> Tuple[Plugin, PluginMetadata]:
        """Load a plugin package directory (``plugin.py`` or ``__init__.py``)."""
        if not directory.is_dir():
            raise PluginLoadError(detail=f"missing plugin package: {directory}")
        candidates = [directory / "plugin.py", directory / "__init__.py"]
        for candidate in candidates:
            if candidate.is_file():
                return self.load_single_file(candidate)
        raise PluginLoadError(detail=f"{directory.name}: no plugin.py or __init__.py")

    def load_path(self, path: pathlib.Path) -> LoadedPlugin:
        """Load any supported plugin layout under ``path``."""
        if path.is_file() and path.suffix == ".py":
            instance, metadata = self.load_single_file(path)
            return LoadedPlugin(instance, metadata, str(path))
        if path.is_dir():
            instance, metadata = self.load_package(path)
            return LoadedPlugin(instance, metadata, str(path))
        raise PluginLoadError(detail=f"unsupported plugin layout: {path}")

    def _materialise(self, module, source: str) -> Tuple[Plugin, PluginMetadata]:
        """Find the Plugin subclass inside an imported module."""
        subclasses: List[type] = []
        for attr in vars(module).values():
            if (
                isinstance(attr, type)
                and issubclass(attr, Plugin)
                and attr is not Plugin
                and attr.__module__ == module.__name__
            ):
                subclasses.append(attr)
        if not subclasses:
            raise PluginLoadError(detail=f"{source}: no Plugin subclass found")
        plugin_cls = subclasses[0]
        try:
            instance = plugin_cls()
            metadata = PluginMetadata.from_dict(
                instance.metadata().to_dict() if hasattr(instance.metadata(), "to_dict") else vars(instance.metadata()),
                source=source,
            )
        except PluginLoadError:
            raise
        except Exception as exc:
            raise PluginLoadError(detail=f"{source}: {exc}") from exc
        return instance, metadata

    def discover(self, plugins_root: pathlib.Path) -> List[pathlib.Path]:
        """Return candidate plugin paths inside ``plugins_root``."""
        if not plugins_root.exists():
            return []
        found: List[pathlib.Path] = []
        for child in sorted(plugins_root.iterdir()):
            if child.name.startswith(".") or child.name == "__pycache__":
                continue
            if child.is_file() and child.suffix == ".py":
                found.append(child)
            elif child.is_dir() and ((child / "plugin.py").exists() or (child / "__init__.py").exists()):
                found.append(child)
        return found
