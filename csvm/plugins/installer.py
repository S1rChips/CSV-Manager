"""Plugin installation and removal."""

from __future__ import annotations

import logging
import pathlib
import shutil
import tempfile
import zipfile
from typing import Optional

import requests

from csvm.core.events import EventNames
from csvm.core.paths import PathResolver
from csvm.exceptions import PluginInstallError
from csvm.plugins.registry import PluginRegistry
from csvm.utils.datetime_utils import timezone_utc
from csvm.version import VersionInfo
from csvm.utils.retry import BackoffStrategy, RetryPolicy

log = logging.getLogger(__name__)


class DownloadedPlugin:
    """A plugin payload fetched from a remote URL."""

    def __init__(self, data: bytes, filename: str) -> None:
        self.data = data
        self.filename = filename

    @property
    def is_zip(self) -> bool:
        """Whether the payload is a zip bundle."""
        return self.filename.lower().endswith(".zip")

    @property
    def is_single_file(self) -> bool:
        """Whether the payload is a single ``.py`` module."""
        return self.filename.lower().endswith(".py")


class PluginDownloader:
    """Fetches plugin payloads over HTTPS with retries."""

    MAX_BYTES = 20 * 1024 * 1024

    def fetch(self, url: str) -> DownloadedPlugin:
        """Download ``url`` and return the payload."""
        retry = RetryPolicy(attempts=3, backoff=BackoffStrategy(base=1.0))

        def once() -> DownloadedPlugin:
            response = requests.get(
                url,
                timeout=(10, 60),
                headers={"User-Agent": VersionInfo.user_agent()},
            )
            response.raise_for_status()
            content = response.content
            if len(content) > self.MAX_BYTES:
                raise PluginInstallError(detail="payload exceeds size limit")
            filename = url.rsplit("/", 1)[-1] or "plugin.py"
            if not (filename.endswith(".py") or filename.endswith(".zip")):
                ctype = response.headers.get("Content-Type", "")
                if "zip" in ctype:
                    filename += ".zip"
                else:
                    filename += ".py"
            return DownloadedPlugin(content, filename)

        try:
            return retry.execute(once, description="plugin download")
        except requests.RequestException as exc:
            raise PluginInstallError(detail=str(exc)) from exc


class PluginInstaller:
    """Installs plugins from URLs or uploads into the plugins directory."""

    def __init__(self, paths: PathResolver, registry: PluginRegistry, bus) -> None:
        self._paths = paths
        self._registry = registry
        self._bus = bus
        self._downloader = PluginDownloader()

    def install_from_url(self, url: str) -> str:
        """Download and install a plugin; returns the plugin name."""
        payload = self._downloader.fetch(url)
        return self._install_payload(payload)

    def install_from_bytes(self, filename: str, data: bytes) -> str:
        """Install a plugin uploaded through the panel."""
        return self._install_payload(DownloadedPlugin(data, filename))

    def _install_payload(self, payload: DownloadedPlugin) -> str:
        plugins_root = self._paths.plugins_root
        plugins_root.mkdir(parents=True, exist_ok=True)
        if payload.is_zip:
            name = self._install_zip(payload)
        elif payload.is_single_file:
            name = self._install_single_file(payload)
        else:
            raise PluginInstallError(detail="payload must be a .py or .zip file")
        self._registry.enable(name)
        self._bus.publish(EventNames.PLUGIN_INSTALLED, plugin=name)
        log.info("Installed plugin %s", name)
        return name

    def _install_zip(self, payload: DownloadedPlugin) -> str:
        with tempfile.TemporaryDirectory() as tmp:
            archive = pathlib.Path(tmp) / payload.filename
            archive.write_bytes(payload.data)
            try:
                with zipfile.ZipFile(archive) as bundle:
                    names = bundle.namelist()
                    top_levels = {n.split("/")[0].rstrip("/") for n in names if n}
                    if len(top_levels) == 1:
                        target = top_levels.pop()
                    else:
                        raise PluginInstallError(detail="zip must contain exactly one top level folder")
                    inner = self._validate_zip_name(target)
                    bundle.extractall(tmp)
            except (zipfile.BadZipFile, PluginInstallError) as exc:
                raise PluginInstallError(detail=str(exc)) from exc
            source = pathlib.Path(tmp) / target
            dest = self._paths.plugin_dir(inner)
            if dest.exists():
                shutil.rmtree(dest)
            shutil.move(str(source), str(dest))
            return inner

    @staticmethod
    def _validate_zip_name(name: str) -> str:
        cleaned = name.strip().strip("/")
        if not cleaned or ".." in cleaned or "/" in cleaned:
            raise PluginInstallError(detail=f"unsafe plugin folder name: {name}")
        return cleaned.replace(" ", "_").lower()

    def _install_single_file(self, payload: DownloadedPlugin) -> str:
        base = pathlib.Path(payload.filename).stem
        name = self._validate_zip_name(base)
        target = self._paths.plugin_dir(f"{name}.py")
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(payload.data)
        return name

    def uninstall(self, name: str, *, keep_state: bool = False) -> None:
        """Remove plugin files from disk and unload it."""
        self._registry.unload(name)
        removed = False
        for candidate in (self._paths.plugin_dir(f"{name}.py"), self._paths.plugin_dir(name)):
            if candidate.exists():
                try:
                    if candidate.is_dir():
                        shutil.rmtree(candidate)
                    else:
                        candidate.unlink()
                    removed = True
                except OSError as exc:
                    raise PluginInstallError(detail=str(exc)) from exc
        if not keep_state:
            self._registry.forget(name)
        self._bus.publish(EventNames.PLUGIN_REMOVED, plugin=name)
        log.info("Uninstalled plugin %s (files removed: %s)", name, removed)
