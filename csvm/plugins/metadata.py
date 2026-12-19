"""Plugin metadata records."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from csvm.exceptions import PluginLoadError
from csvm.utils.validation import InputSanitizer


@dataclass
class PluginMetadata:
    """Descriptive information attached to every plugin."""

    name: str
    version: str
    author: str = ""
    description_en: str = ""
    description_fa: str = ""
    homepage: str = ""

    @classmethod
    def from_dict(cls, data: dict, *, source: str = "unknown") -> "PluginMetadata":
        """Build metadata from a dictionary, validating required fields."""
        name = InputSanitizer.clean_text(str(data.get("name", "")), max_len=64)
        version = InputSanitizer.clean_text(str(data.get("version", "")), max_len=32)
        if not name or not version:
            raise PluginLoadError(detail=f"plugin from {source} must declare name and version")
        return cls(
            name=name.replace(" ", "_").lower(),
            version=version,
            author=InputSanitizer.clean_text(str(data.get("author", "")), max_len=64),
            description_en=InputSanitizer.clean_text(str(data.get("description_en", "")), max_len=300),
            description_fa=InputSanitizer.clean_text(str(data.get("description_fa", "")), max_len=300),
            homepage=InputSanitizer.clean_text(str(data.get("homepage", "")), max_len=200),
        )

    def description(self, language: str) -> str:
        """Return the description for ``language`` with fallback."""
        if language == "fa" and self.description_fa:
            return self.description_fa
        return self.description_en or self.description_fa

    def to_dict(self) -> dict:
        """Serialise metadata for API responses."""
        return {
            "name": self.name,
            "version": self.version,
            "author": self.author,
            "description_en": self.description_en,
            "description_fa": self.description_fa,
            "homepage": self.homepage,
        }


@dataclass
class PluginStoreEntry:
    """One purchasable, sorry, installable entry of the plugin store."""

    name: str
    version: str
    download_url: str
    author: str = ""
    description_en: str = ""
    description_fa: str = ""
    homepage: str = ""

    @classmethod
    def from_dict(cls, data: dict) -> Optional["PluginStoreEntry"]:
        """Parse a catalog entry; returns None for malformed rows."""
        try:
            name = InputSanitizer.clean_text(str(data["name"]), max_len=64)
            url = InputSanitizer.clean_text(str(data["download_url"]), max_len=400)
            version = InputSanitizer.clean_text(str(data.get("version", "1.0")), max_len=32)
        except (KeyError, TypeError):
            return None
        if not name or not url.lower().startswith(("http://", "https://")):
            return None
        return cls(
            name=name.replace(" ", "_").lower(),
            version=version,
            download_url=url,
            author=InputSanitizer.clean_text(str(data.get("author", "")), max_len=64),
            description_en=InputSanitizer.clean_text(str(data.get("description_en", "")), max_len=300),
            description_fa=InputSanitizer.clean_text(str(data.get("description_fa", "")), max_len=300),
            homepage=InputSanitizer.clean_text(str(data.get("homepage", "")), max_len=200),
        )

    def to_dict(self) -> dict:
        """Serialise the store entry for API responses."""
        return {
            "name": self.name,
            "version": self.version,
            "download_url": self.download_url,
            "author": self.author,
            "description_en": self.description_en,
            "description_fa": self.description_fa,
            "homepage": self.homepage,
        }
