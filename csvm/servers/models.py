"""Domain models for CS2 servers managed by CSV Manager."""

from __future__ import annotations

import shlex
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import List, Optional

from csvm import constants
from csvm.core.security import TokenGenerator
from csvm.exceptions import ServerStateError, ValidationError
from csvm.utils.datetime_utils import timezone_utc
from csvm.utils.validation import Validator


class ServerState(str, Enum):
    """Runtime state of a managed server."""

    NOT_INSTALLED = "not_installed"
    INSTALLING = "installing"
    UPDATING = "updating"
    STOPPED = "stopped"
    RUNNING = "running"
    ERROR = "error"

    @classmethod
    def parse(cls, value: str) -> "ServerState":
        """Coerce a stored string into a state, defaulting to not installed."""
        try:
            return cls(value)
        except ValueError:
            return cls.NOT_INSTALLED


class ServerDefaults:
    """Default values applied when creating new servers."""

    @staticmethod
    def hostname() -> str:
        """Default server hostname shown in the browser server list."""
        return "CSV Manager Dedicated Server"

    @staticmethod
    def rcon_password() -> str:
        """A fresh random RCON password."""
        return TokenGenerator.strong_password(14)

    @staticmethod
    def maps() -> List[str]:
        """Curated list of official competitive maps."""
        return list(constants.DEFAULT_MAPS)


@dataclass
class ServerConfig:
    """Persistent configuration of one CS2 dedicated server."""

    id: str
    name: str
    port: int = constants.CS2_DEFAULT_PORT
    map: str = constants.CS2_DEFAULT_MAP
    hostname: str = ""
    startup_players: int = constants.CS2_DEFAULT_STARTUP_PLAYERS
    rcon_enabled: bool = True
    rcon_port: int = 0
    rcon_password: str = ""
    steam_account_token: str = ""
    auto_restart: bool = False
    extra_args: str = ""
    created_at: str = ""
    updated_at: str = ""
    state: str = ServerState.NOT_INSTALLED.value

    def __post_init__(self) -> None:
        now = datetime.now(timezone_utc()).isoformat()
        if not self.created_at:
            self.created_at = now
        if not self.updated_at:
            self.updated_at = now
        if not self.hostname:
            self.hostname = ServerDefaults.hostname()
        if not self.rcon_password:
            self.rcon_password = ServerDefaults.rcon_password()
        if not self.rcon_port:
            self.rcon_port = self.port

    def validate(self) -> None:
        """Validate every field, raising :class:`ValidationError` on failure."""
        Validator.require_slug(self.id, "id")
        Validator.require_text(self.name, "name", min_len=1, max_len=80)
        Validator.require_int(self.port, "port", minimum=1024, maximum=65535)
        Validator.require_int(self.startup_players, "startup_players", minimum=1, maximum=64)
        if self.map not in ServerDefaults.maps():
            raise ValidationError(
                f"Unknown map '{self.map}'", message_key="errors.validation"
            )
        if self.rcon_enabled:
            Validator.require_text(self.rcon_password, "rcon_password", min_len=6, max_len=64)
            Validator.require_int(self.rcon_port, "rcon_port", minimum=1024, maximum=65535)

    def touch(self) -> None:
        """Refresh the last update timestamp."""
        self.updated_at = datetime.now(timezone_utc()).isoformat()

    def to_dict(self) -> dict:
        """Serialise the config for the JSON registry and API."""
        return {
            "id": self.id,
            "name": self.name,
            "port": self.port,
            "map": self.map,
            "hostname": self.hostname,
            "startup_players": self.startup_players,
            "rcon_enabled": self.rcon_enabled,
            "rcon_port": self.rcon_port,
            "rcon_password": self.rcon_password,
            "steam_account_token": self.steam_account_token,
            "auto_restart": self.auto_restart,
            "extra_args": self.extra_args,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "state": self.state,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "ServerConfig":
        """Rebuild a config from stored JSON data."""
        known = {k: data[k] for k in cls.__dataclass_fields__ if k in data}  # type: ignore[attr-defined]
        return cls(**known)

    def redacted(self) -> dict:
        """Serialise with secrets masked for panel display."""
        data = self.to_dict()
        if data.get("rcon_password"):
            data["rcon_password"] = "***"
        if data.get("steam_account_token"):
            data["steam_account_token"] = "***"
        return data


@dataclass
class LaunchOptions:
    """Command line construction for the CS2 dedicated process."""

    binary: Path
    args: List[str] = field(default_factory=list)

    @classmethod
    def build(cls, config: ServerConfig, install_dir: Path) -> "LaunchOptions":
        """Compose the full argv for launching the dedicated server."""
        binary = install_dir / constants.CS2_BINARY_RELPATH
        args: List[str] = [
            str(binary),
            "-dedicated",
            "-port", str(config.port),
            "-max_startup_players", str(config.startup_players),
            "+hostname", config.hostname,
            "+map", config.map,
            "+ip", "0.0.0.0",
        ]
        if config.rcon_enabled:
            args.extend(["+rcon_password", config.rcon_password])
        if config.steam_account_token:
            args.extend(["+sv_setsteamaccount", config.steam_account_token])
        if config.extra_args:
            args.extend(shlex.split(config.extra_args))
        return cls(binary=binary, args=args)

    @property
    def command(self) -> List[str]:
        """The argv list ready for subprocess execution."""
        return self.args


@dataclass
class ServerSummary:
    """Compact runtime view used by list endpoints."""

    id: str
    name: str
    port: int
    state: str
    pid: Optional[int] = None
    uptime_seconds: Optional[float] = None
    map: str = ""
    auto_restart: bool = False
    installed: bool = False

    def to_dict(self) -> dict:
        """Serialise the summary for API responses."""
        return {
            "id": self.id,
            "name": self.name,
            "port": self.port,
            "state": self.state,
            "pid": self.pid,
            "uptime_seconds": self.uptime_seconds,
            "map": self.map,
            "auto_restart": self.auto_restart,
            "installed": self.installed,
        }


@dataclass
class Server:
    """Full server entity combining config and runtime state."""

    config: ServerConfig
    state: ServerState = ServerState.NOT_INSTALLED
    pid: Optional[int] = None
    started_at: Optional[datetime] = None

    def apply_state(self, state: ServerState) -> None:
        """Update the runtime state with a consistency guard."""
        if state is ServerState.RUNNING and self.pid is None:
            raise ServerStateError(detail="running state requires a pid")
        self.state = state

    @property
    def is_installed(self) -> bool:
        """Whether dedicated files exist on disk (approximated by state)."""
        return self.state not in (ServerState.NOT_INSTALLED, ServerState.INSTALLING)

    def to_summary(self) -> ServerSummary:
        """Project the entity into a :class:`ServerSummary`."""
        uptime = None
        if self.started_at is not None:
            uptime = (datetime.now(timezone_utc()) - self.started_at).total_seconds()
        return ServerSummary(
            id=self.config.id,
            name=self.config.name,
            port=self.config.port,
            state=self.state.value,
            pid=self.pid,
            uptime_seconds=uptime,
            map=self.config.map,
            auto_restart=self.config.auto_restart,
            installed=self.is_installed,
        )
