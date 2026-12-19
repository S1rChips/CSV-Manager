"""Common template context for every page render."""

from __future__ import annotations

from typing import Dict

from csvm import constants
from csvm.web.auth import CsrfTokenManager, SessionManager


class TemplateContext:
    """Builds the shared context dictionary for Jinja templates."""

    def __init__(self, translator, config) -> None:
        self._t = translator
        self._config = config

    def base(self, active_nav: str = "") -> Dict[str, object]:
        """Context shared by all pages."""
        return {
            "lang": self._t.code,
            "rtl": self._t.is_rtl(),
            "title": self._config.panel.title or constants.APP_NAME,
            "version": self._version(),
            "username": SessionManager.current_username(),
            "csrf_token": CsrfTokenManager.token(),
            "nav": [
                {"endpoint": "pages.dashboard", "label": self._t.t("nav.dashboard"), "key": "dashboard"},
                {"endpoint": "pages.install", "label": self._t.t("nav.install"), "key": "install"},
                {"endpoint": "pages.files", "label": self._t.t("nav.files"), "key": "files"},
                {"endpoint": "pages.plugins", "label": self._t.t("nav.plugins"), "key": "plugins"},
                {"endpoint": "pages.system", "label": self._t.t("nav.system"), "key": "system"},
                {"endpoint": "pages.settings", "label": self._t.t("nav.settings"), "key": "settings"},
            ],
            "active_nav": active_nav,
            "languages": [
                {"code": code, "name": self._name_of(code)} for code in self._t.available()
            ],
        }

    def _version(self) -> str:
        from csvm.version import APP_VERSION

        return APP_VERSION

    def _name_of(self, code: str) -> str:
        from csvm.i18n.translator import Language

        return Language.parse(code).display_name
