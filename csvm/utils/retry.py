"""Retry and backoff primitives used by network facing components."""

from __future__ import annotations

import random
import time
from typing import Callable, List, Optional, TypeVar

T = TypeVar("T")


class BackoffStrategy:
    """Exponential backoff with jitter, bounded between min and max delays."""

    def __init__(self, base: float = 0.5, factor: float = 2.0, maximum: float = 15.0, jitter: float = 0.2) -> None:
        self.base = base
        self.factor = factor
        self.maximum = maximum
        self.jitter = jitter

    def delay_for(self, attempt: int) -> float:
        """Return the wait time in seconds for attempt number ``attempt``."""
        raw = self.base * (self.factor ** max(0, attempt - 1))
        raw = min(raw, self.maximum)
        jitter = raw * self.jitter * random.random()
        return raw + jitter


class RetryPolicy:
    """Executes a callable with retries, backoff and typed failure reporting."""

    def __init__(self, attempts: int = 3, backoff: Optional[BackoffStrategy] = None, exceptions: tuple = (Exception,)) -> None:
        self.attempts = max(1, attempts)
        self.backoff = backoff or BackoffStrategy()
        self.exceptions = exceptions

    def execute(self, func: Callable[[], T], *, description: str = "operation") -> T:
        """Run ``func`` up to the configured attempt count."""
        errors: List[Exception] = []
        for attempt in range(1, self.attempts + 1):
            try:
                return func()
            except self.exceptions as exc:  # noqa: PERF203 - retries are the point
                errors.append(exc)
                if attempt >= self.attempts:
                    break
                time.sleep(self.backoff.delay_for(attempt))
        last = errors[-1] if errors else None
        raise RuntimeError(f"{description} failed after {self.attempts} attempts") from last
