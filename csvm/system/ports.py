"""Network port availability checks."""

from __future__ import annotations

import socket
from typing import Optional

from csvm.exceptions import PortInUseError


class PortChecker:
    """Checks whether TCP ports can be bound on this host."""

    @staticmethod
    def is_free(port: int, host: str = "0.0.0.0") -> bool:
        """Return True when ``port`` can be bound."""
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            sock.bind((host, port))
            return True
        except OSError:
            return False
        finally:
            sock.close()

    @staticmethod
    def ensure_free(port: int, host: str = "0.0.0.0") -> None:
        """Raise :class:`PortInUseError` when the port cannot be bound."""
        if not PortChecker.is_free(port, host):
            raise PortInUseError(detail=str(port))

    @staticmethod
    def find_free(start: int, tries: int = 20, host: str = "0.0.0.0") -> Optional[int]:
        """Find the first free port scanning upward from ``start``."""
        for candidate in range(start, start + tries):
            if PortChecker.is_free(candidate, host):
                return candidate
        return None
