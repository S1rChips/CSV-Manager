"""Plugin subsystem: base classes, loading, registry, installer and store."""

from __future__ import annotations

from csvm.plugins.api import PluginAPI
from csvm.plugins.base import Plugin, PluginContext
from csvm.plugins.installer import PluginInstaller
from csvm.plugins.loader import LoadedPlugin, PluginLoader
from csvm.plugins.metadata import PluginMetadata, PluginStoreEntry
from csvm.plugins.registry import PluginRegistry
from csvm.plugins.store import CatalogResponse, PluginStore

__all__ = [
    "CatalogResponse",
    "LoadedPlugin",
    "Plugin",
    "PluginAPI",
    "PluginContext",
    "PluginInstaller",
    "PluginLoader",
    "PluginMetadata",
    "PluginRegistry",
    "PluginStore",
    "PluginStoreEntry",
]
