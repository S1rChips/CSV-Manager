"""Bilingual (Persian / English) translation layer."""

from __future__ import annotations

import json
import logging
import pathlib
from enum import Enum
from typing import Any, Dict, Optional

from csvm import constants
from csvm.exceptions import I18nError

log = logging.getLogger(__name__)


class Language(Enum):
    """Languages shipped with CSV Manager."""

    ENGLISH = "en"
    PERSIAN = "fa"

    @property
    def rtl(self) -> bool:
        """Whether the language is written right to left."""
        return self is Language.PERSIAN

    @property
    def display_name(self) -> str:
        """Human readable language name."""
        return "English" if self is Language.ENGLISH else "فارسی"

    @classmethod
    def parse(cls, value: str) -> "Language":
        """Parse a language code with English fallback."""
        try:
            return cls(value)
        except ValueError:
            return cls.ENGLISH


class LocaleRepository:
    """Loads and caches JSON locale catalogs from disk."""

    def __init__(self, catalogs: Dict[str, Dict[str, Any]]) -> None:
        self._catalogs = catalogs

    @classmethod
    def load_bundled(cls, locale_dir: Optional[pathlib.Path] = None) -> "LocaleRepository":
        """Load every ``*.json`` catalog next to this module."""
        directory = pathlib.Path(locale_dir or pathlib.Path(__file__).parent / "locales")
        catalogs: Dict[str, Dict[str, Any]] = {}
        if not directory.exists():
            raise I18nError(detail=f"locale directory missing: {directory}")
        for path in sorted(directory.glob("*.json")):
            try:
                catalogs[path.stem.lower()] = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError as exc:
                log.error("Invalid locale file %s: %s", path, exc)
        if not catalogs:
            raise I18nError(detail="no locale catalogs found")
        return cls(catalogs)

    def languages(self) -> list:
        """Available language codes."""
        return sorted(self._catalogs.keys())

    def catalog(self, language: str) -> Dict[str, Any]:
        """Full catalog for ``language`` with English fallback merge."""
        lang = Language.parse(language).value
        base = self._catalogs.get(constants.DEFAULT_LANGUAGE, {})
        specific = self._catalogs.get(lang)
        if specific is None:
            return base
        if lang == constants.DEFAULT_LANGUAGE:
            return specific
        return {**base, **specific}

    def has(self, language: str) -> bool:
        """Whether a catalog exists for ``language``."""
        return language in self._catalogs


class Translator:
    """Resolves dotted translation keys for the active language."""

    def __init__(self, repository: LocaleRepository) -> None:
        self._repository = repository
        self._language = Language.parse(constants.DEFAULT_LANGUAGE)

    @property
    def language(self) -> Language:
        """Active language enum."""
        return self._language

    @property
    def code(self) -> str:
        """Active language code."""
        return self._language.value

    def set_language(self, value: str) -> None:
        """Switch the active language when available."""
        code = (value or constants.DEFAULT_LANGUAGE).lower()
        if self._repository.has(code):
            self._language = Language.parse(code)
        else:
            log.warning("Unsupported language '%s'; keeping %s", value, self.code)

    def available(self) -> list:
        """Available language codes."""
        return self._repository.languages()

    def is_rtl(self) -> bool:
        """Whether the active language is right to left."""
        return self._language.rtl

    def t(self, key: str, **kwargs) -> str:
        """Resolve ``section.name`` keys against the active catalog."""
        catalog = self._repository.catalog(self.code)
        node: Any = catalog
        for part in key.split("."):
            if not isinstance(node, dict) or part not in node:
                return key
            node = node[part]
        if not isinstance(node, str):
            return key
        if kwargs:
            try:
                return node.format(**kwargs)
            except (KeyError, IndexError, ValueError):
                return node
        return node

    def full_catalog(self) -> Dict[str, Any]:
        """The active language catalog for the frontend."""
        return self._repository.catalog(self.code)


class LocaleFormatter:
    """Locale aware formatting helpers."""

    PERSIAN_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")

    @classmethod
    def localize_digits(cls, text: str, language: str) -> str:
        """Convert ASCII digits to Persian digits for the Persian locale."""
        if Language.parse(language) is Language.PERSIAN:
            return text.translate(cls.PERSIAN_DIGITS)
        return text
