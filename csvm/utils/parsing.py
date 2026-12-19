"""Parsers for external tool output.

These classes translate raw SteamCMD and configuration output into structured
data so upper layers never parse strings themselves.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Dict, List, Optional


@dataclass
class ProgressSample:
    """A single progress observation extracted from tool output."""

    percent: float
    stage: str
    raw_line: str


class SteamProgressParser:
    """Extracts download/update progress from SteamCMD console lines."""

    STATE_PATTERN = re.compile(
        r"Update state \((0x[0-9a-fA-F]+)\)\s+([a-zA-Z ]+),\s*progress:\s*([0-9]+(?:\.[0-9]+)?)"
    )
    STAGE_MAP = {
        "0x61": "preparing",
        "0x71": "fetching",
        "0x81": "downloading",
        "0x91": "committing",
        "0xb1": "updating",
        "0xc1": "patching",
        "0xd1": "validating",
    }

    def parse(self, line: str) -> Optional[ProgressSample]:
        """Return a :class:`ProgressSample` when ``line`` carries progress."""
        match = self.STATE_PATTERN.search(line)
        if not match:
            return None
        code, stage, percent = match.groups()
        mapped = self.STAGE_MAP.get(code.lower(), stage.strip().lower().replace(" ", "_"))
        try:
            value = float(percent)
        except ValueError:
            return None
        return ProgressSample(percent=max(0.0, min(100.0, value)), stage=mapped, raw_line=line.strip())

    def is_error_line(self, line: str) -> Optional[str]:
        """Detect well known SteamCMD fatal error fragments."""
        lowered = line.lower()
        markers = [
            ("error! missing", "missing_dependency"),
            ("steam client update", "client_update"),
            ("download failed", "download_failed"),
            ("corrupt download", "corrupt_download"),
            ("not available on this server", "unavailable"),
            ("access denied", "access_denied"),
            ("no subscription", "no_license"),
        ]
        for marker, code in markers:
            if marker in lowered:
                return code
        return None


class OutputParser:
    """Generic line oriented output collector with error filtering."""

    def __init__(self, keep_lines: int = 400) -> None:
        self.keep_lines = keep_lines
        self._lines: List[str] = []

    def feed(self, line: str) -> None:
        """Store one output line, trimming history to ``keep_lines``."""
        self._lines.append(line)
        if len(self._lines) > self.keep_lines:
            del self._lines[: len(self._lines) - self.keep_lines]

    @property
    def lines(self) -> List[str]:
        """Return the retained output lines."""
        return list(self._lines)

    def tail(self, count: int = 12) -> str:
        """Return the last ``count`` lines joined for error messages."""
        return "\n".join(self._lines[-count:])


class KeyValueParser:
    """Parses ``key value`` pairs from flat configuration style text."""

    PAIR_PATTERN = re.compile(r'^\s*"?([A-Za-z0-9_.\-]+)"?\s+"?([^"\n]*)"?\s*$')

    def parse(self, text: str) -> Dict[str, str]:
        """Return a mapping of all key value pairs found in ``text``."""
        result: Dict[str, str] = {}
        for line in text.splitlines():
            match = self.PAIR_PATTERN.match(line)
            if match:
                result[match.group(1)] = match.group(2).strip()
        return result
