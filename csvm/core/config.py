"""Panel configuration loading, validation and persistence.

Configuration lives in a single JSON file managed by :class:`ConfigManager`
with defaults defined by :class:`ConfigSchema`. Secrets (panel password hash
and session secret key) are generated on first run.
"""

from __future__ import annotations

import json
import logging
import pathlib
import threading
from dataclasses import dataclass
from typing import Any, Dict, Optional

from csvm import constants
from csvm.core.security import PasswordHasher, TokenGenerator
from csvm.exceptions import ConfigFileError, ConfigValidationError

log = logging.getLogger(__name__)


class ConfigSchema:
    """Describes defaults and allowed ranges for configuration keys."""

    DEFAULTS: Dict[str, Any] = {
        "panel": {
            "host": constants.DEFAULT_PANEL_HOST,
            "port": constants.DEFAULT_PANEL_PORT,
            "username": "admin",
            "password_hash": "",
            "secret_key": "",
            "language": constants.DEFAULT_LANGUAGE,
            "title": constants.APP_NAME,
        },
        "paths": {
            "servers_root": "",
            "steamcmd_dir": "",
        },
        "features": {
            "auto_restart_default": False,
            "rcon_enabled_default": True,
        },
        "advanced": {
            "install_timeout": 7200,
            "login_max_attempts": constants.LOGIN_MAX_ATTEMPTS,
            "plugin_store_url": constants.PLUGIN_STORE_CATALOG_URL,
        },
    }

    @classmethod
    def merge_defaults(cls, data: Dict[str, Any]) -> Dict[str, Any]:
        """Deep merge stored configuration over the defaults."""
        merged = json.loads(json.dumps(cls.DEFAULTS))
        for section, values in (data or {}).items():
            if isinstance(values, dict) and isinstance(merged.get(section), dict):
                merged[section].update(values)
            else:
                merged[section] = values
        return merged

    @classmethod
    def validate(cls, data: Dict[str, Any]) -> None:
        """Raise :class:`ConfigValidationError` when values are out of range."""
        panel = data.get("panel", {})
        port = panel.get("port", constants.DEFAULT_PANEL_PORT)
        if not isinstance(port, int) or not (1 <= port <= 65535):
            raise ConfigValidationError(detail="panel.port must be an integer 1-65535")
        language = panel.get("language", constants.DEFAULT_LANGUAGE)
        if language not in constants.SUPPORTED_LANGUAGES:
            raise ConfigValidationError(
                detail=f"panel.language must be one of {constants.SUPPORTED_LANGUAGES}"
            )
        advanced = data.get("advanced", {})
        timeout = advanced.get("install_timeout", constants.CONSOLE_BUFFER_SIZE)
        if not isinstance(timeout, int) or timeout < 60:
            raise ConfigValidationError(detail="advanced.install_timeout must be >= 60")


@dataclass
class PanelConfig:
    """Typed view over the ``panel`` section of the configuration."""

    host: str
    port: int
    username: str
    password_hash: str
    secret_key: str
    language: str
    title: str

    @classmethod
    def from_section(cls, section: Dict[str, Any]) -> "PanelConfig":
        """Build the typed panel config from a raw section mapping."""
        return cls(
            host=str(section.get("host", constants.DEFAULT_PANEL_HOST)),
            port=int(section.get("port", constants.DEFAULT_PANEL_PORT)),
            username=str(section.get("username", "admin")),
            password_hash=str(section.get("password_hash", "")),
            secret_key=str(section.get("secret_key", "")),
            language=str(section.get("language", constants.DEFAULT_LANGUAGE)),
            title=str(section.get("title", constants.APP_NAME)),
        )


class ConfigManager:
    """Loads, validates, mutates and persists ``config.json``."""

    def __init__(self, config_file: pathlib.Path) -> None:
        self._file = pathlib.Path(config_file)
        self._lock = threading.RLock()
        self._data: Dict[str, Any] = {}
        self.load()

    @property
    def file(self) -> pathlib.Path:
        """Backing configuration file path."""
        return self._file

    def load(self) -> None:
        """Load configuration from disk, creating defaults when missing."""
        with self._lock:
            if self._file.exists():
                try:
                    raw = json.loads(self._file.read_text(encoding="utf-8"))
                except json.JSONDecodeError as exc:
                    raise ConfigFileError(detail=f"{self._file}: {exc}") from exc
            else:
                raw = {}
            self._data = ConfigSchema.merge_defaults(raw)
            self._ensure_secrets()
            ConfigSchema.validate(self._data)

    def _ensure_secrets(self) -> None:
        """Generate the session secret key on first run."""
        panel = self._data.setdefault("panel", {})
        if not panel.get("secret_key"):
            panel["secret_key"] = TokenGenerator.secret_key()
            log.info("Generated new panel session secret key")

    def save(self) -> None:
        """Persist the current configuration atomically."""
        with self._lock:
            self._file.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._file.with_suffix(".tmp")
            tmp.write_text(json.dumps(self._data, indent=2, ensure_ascii=False), encoding="utf-8")
            tmp.replace(self._file)

    @property
    def data(self) -> Dict[str, Any]:
        """Deep copy of the whole configuration mapping."""
        return json.loads(json.dumps(self._data))

    @property
    def panel(self) -> PanelConfig:
        """Typed panel section."""
        return PanelConfig.from_section(self._data.get("panel", {}))

    def get(self, dotted_key: str, default: Any = None) -> Any:
        """Read ``section.key`` style values."""
        node: Any = self._data
        for part in dotted_key.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node

    def set(self, dotted_key: str, value: Any) -> None:
        """Write ``section.key`` style values and persist."""
        with self._lock:
            parts = dotted_key.split(".")
            node = self._data
            for part in parts[:-1]:
                node = node.setdefault(part, {})
            node[parts[-1]] = value
            ConfigSchema.validate(self._data)
            self.save()

    # -- credential management ---------------------------------------------

    def set_credentials(self, username: str, password: str) -> None:
        """Update the panel username and password hash together."""
        if not username or not password:
            raise ConfigValidationError(detail="username and password are required")
        with self._lock:
            self._data.setdefault("panel", {})
            self._data["panel"]["username"] = username
            self._data["panel"]["password_hash"] = PasswordHasher.hash(password)
            self.save()

    def verify_credentials(self, username: str, password: str) -> bool:
        """Return True when the credentials match the stored hash."""
        panel = self._data.get("panel", {})
        stored_hash = panel.get("password_hash", "")
        if not stored_hash:
            return False
        if username != panel.get("username", "admin"):
            return False
        return PasswordHasher.verify(password, stored_hash)
