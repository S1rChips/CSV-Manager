"""Input validation and sanitising helpers shared by API and CLI layers."""

from __future__ import annotations

import re
from typing import Iterable, Optional

from csvm.exceptions import ValidationError

SLUG_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
FILENAME_PATTERN = re.compile(r"^[A-Za-z0-9._\-]{1,128}$")


class Validator:
    """Reusable validation rules that raise :class:`ValidationError`."""

    @staticmethod
    def require_text(value: Optional[str], field: str, *, min_len: int = 1, max_len: int = 200) -> str:
        """Require a non empty text value within length bounds."""
        if value is None or not isinstance(value, str):
            raise ValidationError(f"Field '{field}' is required", message_key="errors.validation")
        cleaned = value.strip()
        if len(cleaned) < min_len or len(cleaned) > max_len:
            raise ValidationError(
                f"Field '{field}' must be between {min_len} and {max_len} characters",
                message_key="errors.validation",
            )
        return cleaned

    @staticmethod
    def require_slug(value: Optional[str], field: str = "id") -> str:
        """Require a lowercase slug usable as a directory name."""
        cleaned = Validator.require_text(value, field, max_len=32)
        if not SLUG_PATTERN.match(cleaned):
            raise ValidationError(
                f"Field '{field}' must match [a-z0-9][a-z0-9_-] up to 32 chars",
                message_key="errors.validation",
            )
        return cleaned

    @staticmethod
    def require_int(value, field: str, *, minimum: int, maximum: int) -> int:
        """Require an integer inside an inclusive range."""
        try:
            number = int(value)
        except (TypeError, ValueError) as exc:
            raise ValidationError(f"Field '{field}' must be an integer", message_key="errors.validation") from exc
        if number < minimum or number > maximum:
            raise ValidationError(
                f"Field '{field}' must be between {minimum} and {maximum}",
                message_key="errors.validation",
            )
        return number

    @staticmethod
    def require_choice(value: str, field: str, choices: Iterable[str]) -> str:
        """Require the value to be one of ``choices``."""
        allowed = list(choices)
        if value not in allowed:
            raise ValidationError(
                f"Field '{field}' must be one of: {', '.join(allowed)}",
                message_key="errors.validation",
            )
        return value


class InputSanitizer:
    """Cleans free text input before it is stored or echoed back."""

    CONTROL_PATTERN = re.compile(r"[\x00-\x1f\x7f]")

    @classmethod
    def clean_text(cls, value: str, *, max_len: int = 200) -> str:
        """Strip control characters and clamp length."""
        cleaned = cls.CONTROL_PATTERN.sub("", value or "").strip()
        return cleaned[:max_len]

    @staticmethod
    def safe_filename(value: str) -> str:
        """Reject filenames outside the conservative whitelist."""
        cleaned = (value or "").strip()
        if not FILENAME_PATTERN.match(cleaned) or cleaned.startswith("."):
            raise ValidationError("Illegal file name", message_key="errors.validation")
        return cleaned
