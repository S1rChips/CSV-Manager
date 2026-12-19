"""Persistent registry of managed servers (``servers.json``)."""

from __future__ import annotations

import json
import logging
import pathlib
import threading
from typing import Dict, List, Optional

from csvm.core.paths import PathResolver
from csvm.exceptions import ServerAlreadyExistsError, ServerNotFoundError, ValidationError
from csvm.servers.models import ServerConfig

log = logging.getLogger(__name__)


class ServerRegistry:
    """Thread safe CRUD store for server configurations."""

    def __init__(self, paths: PathResolver) -> None:
        self._file = paths.servers_registry_file
        self._lock = threading.RLock()
        self._servers: Dict[str, ServerConfig] = {}
        self.load()

    def load(self) -> None:
        """Load the registry from disk; a missing file means empty."""
        with self._lock:
            if not self._file.exists():
                self._servers = {}
                return
            try:
                raw = json.loads(self._file.read_text(encoding="utf-8"))
                self._servers = {
                    item["id"]: ServerConfig.from_dict(item)
                    for item in raw.get("servers", [])
                }
            except (json.JSONDecodeError, KeyError, TypeError) as exc:
                log.error("Corrupt server registry %s: %s", self._file, exc)
                self._servers = {}

    def save(self) -> None:
        """Atomically persist the registry."""
        with self._lock:
            payload = {"servers": [cfg.to_dict() for cfg in self._servers.values()]}
            self._file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._file.with_suffix(".tmp")
            tmp.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self._file)

    def add(self, config: ServerConfig) -> ServerConfig:
        """Register a new server; raises when the id already exists."""
        with self._lock:
            if config.id in self._servers:
                raise ServerAlreadyExistsError(detail=config.id)
            self._servers[config.id] = config
            self.save()
        log.info("Registered server %s on port %s", config.id, config.port)
        return config

    def update(self, config: ServerConfig) -> ServerConfig:
        """Replace the stored config for an existing server."""
        with self._lock:
            if config.id not in self._servers:
                raise ServerNotFoundError(detail=config.id)
            config.touch()
            self._servers[config.id] = config
            self.save()
        return config

    def patch(self, server_id: str, **changes) -> ServerConfig:
        """Apply field changes to a stored config atomically."""
        with self._lock:
            config = self.get(server_id)
            allowed = set(ServerConfig.__dataclass_fields__)  # type: ignore[attr-defined]
            unknown = set(changes) - allowed
            if unknown:
                raise ValidationError(detail=f"unknown fields: {', '.join(sorted(unknown))}")
            for key, value in changes.items():
                setattr(config, key, value)
            config.validate()
            return self.update(config)

    def remove(self, server_id: str) -> ServerConfig:
        """Delete a server from the registry."""
        with self._lock:
            config = self.get(server_id)
            del self._servers[server_id]
            self.save()
        log.info("Removed server %s from registry", server_id)
        return config

    def get(self, server_id: str) -> ServerConfig:
        """Return a stored config; raises :class:`ServerNotFoundError`."""
        with self._lock:
            if server_id not in self._servers:
                raise ServerNotFoundError(detail=server_id)
            return self._servers[server_id]

    def find(self, server_id: str) -> Optional[ServerConfig]:
        """Like :meth:`get` but returns None instead of raising."""
        with self._lock:
            return self._servers.get(server_id)

    def list(self) -> List[ServerConfig]:
        """All registered server configs ordered by creation time."""
        with self._lock:
            return sorted(self._servers.values(), key=lambda c: c.created_at)

    def ids(self) -> List[str]:
        """All registered server ids."""
        with self._lock:
            return list(self._servers.keys())

    def count(self) -> int:
        """Number of registered servers."""
        with self._lock:
            return len(self._servers)

    @property
    def file(self) -> pathlib.Path:
        """Backing registry file path."""
        return self._file
