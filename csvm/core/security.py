"""Security primitives: password hashing, token generation, rate limiting."""

from __future__ import annotations

import base64
import hashlib
import secrets
import threading
import time
from typing import Dict, Optional, Tuple


class PasswordHasher:
    """PBKDF2-SHA256 password hashing with per-password salt."""

    ALGORITHM = "pbkdf2_sha256"
    ITERATIONS = 120_000
    SALT_BYTES = 16
    KEY_BYTES = 32

    @classmethod
    def hash(cls, password: str) -> str:
        """Return a salted PBKDF2 hash string for ``password``."""
        salt = secrets.token_bytes(cls.SALT_BYTES)
        derived = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), salt, cls.ITERATIONS, dklen=cls.KEY_BYTES
        )
        salt_b64 = base64.b64encode(salt).decode("ascii")
        key_b64 = base64.b64encode(derived).decode("ascii")
        return f"{cls.ALGORITHM}${cls.ITERATIONS}${salt_b64}${key_b64}"

    @classmethod
    def verify(cls, password: str, stored: str) -> bool:
        """Constant time verification of ``password`` against ``stored``."""
        try:
            algorithm, iterations, salt_b64, key_b64 = stored.split("$", 3)
            if algorithm != cls.ALGORITHM:
                return False
            salt = base64.b64decode(salt_b64)
            expected = base64.b64decode(key_b64)
            derived = hashlib.pbkdf2_hmac(
                "sha256", password.encode("utf-8"), salt, int(iterations), dklen=len(expected)
            )
            return secrets.compare_digest(derived, expected)
        except (ValueError, TypeError):
            return False


class TokenGenerator:
    """Cryptographically strong random token helpers."""

    @staticmethod
    def secret_key(length: int = 32) -> str:
        """Return a URL safe secret key for signing sessions."""
        return secrets.token_urlsafe(length)

    @staticmethod
    def access_token(length: int = 24) -> str:
        """Return a short lived access token."""
        return secrets.token_urlsafe(length)

    @staticmethod
    def strong_password(length: int = 16) -> str:
        """Return a random password containing lower, upper, digit and symbol."""
        if length < 8:
            length = 8
        alphabet_sets = [
            "abcdefghijkmnopqrstuvwxyz",
            "ABCDEFGHJKLMNPQRSTUVWXYZ",
            "23456789",
            "!@#$%^&*-_=+",
        ]
        chars = [secrets.choice(s) for s in alphabet_sets]
        all_chars = "".join(alphabet_sets)
        chars.extend(secrets.choice(all_chars) for _ in range(length - len(chars)))
        return "".join(chars)


class LoginRateLimiter:
    """Sliding window rate limiter protecting the panel login form."""

    def __init__(self, max_attempts: int = 5, window_seconds: int = 600) -> None:
        self._max = max(1, max_attempts)
        self._window = max(1, window_seconds)
        self._lock = threading.Lock()
        self._failures: Dict[str, Tuple[float, ...]] = {}

    def _prune(self, now: float, key: str) -> Tuple[float, ...]:
        entries = self._failures.get(key, ())
        cutoff = now - self._window
        return tuple(ts for ts in entries if ts > cutoff)

    def is_locked(self, key: str) -> Optional[int]:
        """Return remaining lockout seconds when locked, otherwise None."""
        now = time.monotonic()
        with self._lock:
            recent = self._prune(now, key)
            if len(recent) < self._max:
                return None
            oldest = recent[0]
            return max(1, int(self._window - (now - oldest)))

    def record_failure(self, key: str) -> None:
        """Store one failed attempt for ``key``."""
        now = time.monotonic()
        with self._lock:
            recent = self._prune(now, key)
            self._failures[key] = recent + (now,)

    def reset(self, key: str) -> None:
        """Clear failure history for ``key`` (after successful login)."""
        with self._lock:
            self._failures.pop(key, None)
