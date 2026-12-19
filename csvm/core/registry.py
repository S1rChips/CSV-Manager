"""Minimal dependency injection container used by :class:`Application`."""

from __future__ import annotations

import threading
from typing import Any, Callable, Dict, Optional


class ServiceRegistry:
    """Thread safe lazy factory registry.

    Services register a factory under a name; instances are created on first
    access and cached, which keeps startup cheap and avoids import cycles.
    """

    def __init__(self) -> None:
        self._lock = threading.RLock()
        self._factories: Dict[str, Callable[[], Any]] = {}
        self._instances: Dict[str, Any] = {}

    def register(self, name: str, factory: Callable[[], Any], *, singleton: bool = True) -> None:
        """Register a factory under ``name``.

        Singleton factories (default) create one shared instance; transient
        factories create a fresh instance on every access.
        """
        with self._lock:
            self._factories[name] = (factory if singleton else lambda f=factory: f())

    def get(self, name: str) -> Any:
        """Return the cached instance, creating it when needed."""
        with self._lock:
            if name in self._instances:
                return self._instances[name]
            if name not in self._factories:
                raise KeyError(f"Service '{name}' is not registered")
            instance = self._factories[name]()
            self._instances[name] = instance
            return instance

    def has(self, name: str) -> bool:
        """Whether a factory is registered under ``name``."""
        with self._lock:
            return name in self._factories

    def set_instance(self, name: str, instance: Any) -> None:
        """Pre-seed an instance, bypassing the factory."""
        with self._lock:
            self._instances[name] = instance

    def reset(self, name: Optional[str] = None) -> None:
        """Drop cached instances (all when ``name`` is None)."""
        with self._lock:
            if name is None:
                self._instances.clear()
            else:
                self._instances.pop(name, None)
