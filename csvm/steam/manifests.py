"""Valve ACF manifest parsing (``appmanifest_*.acf``)."""

from __future__ import annotations

import logging
import pathlib
import re
from typing import Dict, Optional

log = logging.getLogger(__name__)

TOKEN_PATTERN = re.compile(r'"(?:[^"\\]|\\.)*"|\{|\}')


class AcfManifest:
    """Represents a parsed ACF key/value document."""

    def __init__(self, data: Dict[str, object]) -> None:
        self._data = data

    @classmethod
    def parse(cls, text: str) -> "AcfManifest":
        """Parse the ACF text format into nested mappings."""
        tokens = TOKEN_PATTERN.findall(text)
        pos = 0

        def parse_block() -> Dict[str, object]:
            nonlocal pos
            result: Dict[str, object] = {}
            while pos < len(tokens):
                token = tokens[pos]
                pos += 1
                if token == "}":
                    return result
                key = cls._unwrap(token)
                if pos >= len(tokens):
                    result[key] = ""
                    break
                nxt = tokens[pos]
                if nxt == "{":
                    pos += 1
                    result[key] = parse_block()
                else:
                    pos += 1
                    result[key] = cls._unwrap(nxt)
            return result

        return cls(parse_block())

    @staticmethod
    def _unwrap(token: str) -> str:
        if token.startswith('"') and token.endswith('"') and len(token) >= 2:
            return token[1:-1]
        return token

    def get(self, dotted_key: str, default: Optional[str] = None) -> Optional[str]:
        """Read a nested value such as ``depots.730.maxsize``."""
        node: object = self._data
        for part in dotted_key.split("."):
            if not isinstance(node, dict) or part not in node:
                return default
            node = node[part]
        return node if isinstance(node, str) else default


class AppManifestParser:
    """Reads app manifests from server installation directories."""

    def build_id(self, manifest_path: pathlib.Path) -> Optional[str]:
        """Return the ``buildid`` recorded in the manifest, when readable."""
        try:
            text = pathlib.Path(manifest_path).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            log.warning("Cannot read manifest %s: %s", manifest_path, exc)
            return None
        manifest = AcfManifest.parse(text)
        return manifest.get("buildid")

    def installed_size_mb(self, manifest_path: pathlib.Path) -> Optional[float]:
        """Return the installed size in megabytes when the manifest lists it."""
        try:
            text = pathlib.Path(manifest_path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            return None
        manifest = AcfManifest.parse(text)
        raw = manifest.get("SizeOnDisk")
        if not raw or not str(raw).isdigit():
            return None
        return round(int(raw) / (1024 * 1024), 1)
