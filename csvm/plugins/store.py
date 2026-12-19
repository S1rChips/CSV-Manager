"""Remote plugin store backed by a JSON catalog."""

from __future__ import annotations

import logging
from typing import List, Optional

import requests

from csvm.core.config import ConfigManager
from csvm.exceptions import PluginInstallError
from csvm.plugins.metadata import PluginStoreEntry
from csvm.utils.datetime_utils import timezone_utc
from csvm.utils.retry import BackoffStrategy, RetryPolicy
from csvm.version import VersionInfo

log = logging.getLogger(__name__)


class CatalogResponse:
    """Parsed remote catalog with metadata about the fetch."""

    def __init__(self, entries: List[PluginStoreEntry], fetched_at: str, source_url: str) -> None:
        self.entries = entries
        self.fetched_at = fetched_at
        self.source_url = source_url


class PluginStore:
    """Reads the shared plugin catalog for one click installation."""

    TIMEOUT = (10, 30)

    def __init__(self, config: ConfigManager) -> None:
        self._config = config

    @property
    def catalog_url(self) -> str:
        """Currently configured catalog URL."""
        return str(self._config.get("advanced.plugin_store_url", ""))

    def fetch(self) -> CatalogResponse:
        """Download and parse the plugin catalog."""
        url = self.catalog_url
        if not url:
            raise PluginInstallError(detail="plugin store URL is not configured")

        def once() -> dict:
            response = requests.get(url, timeout=self.TIMEOUT, headers={"User-Agent": VersionInfo.user_agent()})
            response.raise_for_status()
            return response.json()

        try:
            data = RetryPolicy(attempts=2, backoff=BackoffStrategy(base=1.0)).execute(
                once, description="plugin catalog fetch"
            )
        except (requests.RequestException, ValueError) as exc:
            raise PluginInstallError(detail=str(exc)) from exc

        raw_entries = data.get("plugins", data if isinstance(data, list) else [])
        entries = [e for e in (PluginStoreEntry.from_dict(item) for item in raw_entries) if e is not None]
        return CatalogResponse(entries, timezone_utc().isoformat(), url)

    def search(self, entries: List[PluginStoreEntry], query: str) -> List[PluginStoreEntry]:
        """Filter catalog entries by a case insensitive name substring."""
        needle = (query or "").strip().lower()
        if not needle:
            return entries
        return [e for e in entries if needle in e.name.lower() or needle in e.description_en.lower()]
