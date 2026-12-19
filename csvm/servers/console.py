"""In-memory console output capture for running servers."""

from __future__ import annotations

import threading
from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Deque, List, Optional

from csvm.utils.datetime_utils import timezone_utc


@dataclass(frozen=True)
class ConsoleLine:
    """One captured console output line."""

    seq: int
    text: str
    timestamp: str

    def to_dict(self) -> dict:
        """Serialise the line for API responses."""
        return {"seq": self.seq, "text": self.text, "timestamp": self.timestamp}


class ConsoleBuffer:
    """Bounded, thread safe buffer of recent console output."""

    def __init__(self, capacity: int = 4000) -> None:
        self._lock = threading.RLock()
        self._lines: Deque[ConsoleLine] = deque(maxlen=capacity)
        self._next_seq = 1

    def append(self, text: str) -> ConsoleLine:
        """Store one output line and return it."""
        line = ConsoleLine(
            seq=self._next_seq,
            text=text.rstrip("\r\n"),
            timestamp=datetime.now(timezone_utc()).isoformat(),
        )
        self._next_seq += 1
        with self._lock:
            self._lines.append(line)
        return line

    def since(self, seq: int) -> List[ConsoleLine]:
        """All lines with ``seq`` greater than the given marker."""
        with self._lock:
            return [line for line in self._lines if line.seq > seq]

    def tail(self, count: int = 100) -> List[ConsoleLine]:
        """The most recent ``count`` lines."""
        with self._lock:
            items = list(self._lines)
        return items[-count:]

    def clear(self) -> None:
        """Drop all buffered lines (sequence numbering continues)."""
        with self._lock:
            self._lines.clear()

    def last_seq(self) -> int:
        """The current highest sequence number."""
        with self._lock:
            return self._next_seq - 1
