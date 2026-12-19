"""Lightweight in-process event bus for cross module notifications."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Dict, List

from csvm.utils.datetime_utils import timezone_utc


@dataclass(frozen=True)
class EventNames:
    """Canonical event names published by the application."""

    SERVER_CREATED = "server.created"
    SERVER_REMOVED = "server.removed"
    SERVER_STARTED = "server.started"
    SERVER_STOPPED = "server.stopped"
    SERVER_CRASHED = "server.crashed"
    INSTALL_STARTED = "install.started"
    INSTALL_FINISHED = "install.finished"
    INSTALL_FAILED = "install.failed"
    PLUGIN_INSTALLED = "plugin.installed"
    PLUGIN_REMOVED = "plugin.removed"
    CONSOLE_LINE = "console.line"


@dataclass
class Event:
    """A single published event with payload and timestamp."""

    name: str
    payload: Dict[str, object] = field(default_factory=dict)
    timestamp: str = ""

    def __post_init__(self) -> None:
        if not self.timestamp:
            self.timestamp = datetime.now(timezone_utc()).isoformat()


Handler = Callable[[Event], None]


class EventBus:
    """Thread safe publish/subscribe bus with bounded history."""

    def __init__(self, history_size: int = 200) -> None:
        self._lock = threading.RLock()
        self._handlers: Dict[str, List[Handler]] = {}
        self._history: List[Event] = []
        self._history_size = history_size

    def subscribe(self, name: str, handler: Handler) -> None:
        """Register ``handler`` for events named ``name``."""
        with self._lock:
            self._handlers.setdefault(name, []).append(handler)

    def unsubscribe(self, name: str, handler: Handler) -> None:
        """Remove a previously registered handler; missing entries are ignored."""
        with self._lock:
            handlers = self._handlers.get(name, [])
            if handler in handlers:
                handlers.remove(handler)

    def publish(self, name: str, **payload) -> Event:
        """Publish an event to all subscribers and store it in history."""
        event = Event(name=name, payload=payload)
        with self._lock:
            self._history.append(event)
            if len(self._history) > self._history_size:
                del self._history[: len(self._history) - self._history_size]
            handlers = list(self._handlers.get(name, []))
        for handler in handlers:
            try:
                handler(event)
            except Exception:  # subscriber errors must not break publishers
                import logging

                logging.getLogger(__name__).exception("Event handler failed for %s", name)
        return event

    def history(self, name: str | None = None, limit: int = 50) -> List[Event]:
        """Return recent events, optionally filtered by name."""
        with self._lock:
            events = [e for e in self._history if name is None or e.name == name]
        return events[-limit:]
