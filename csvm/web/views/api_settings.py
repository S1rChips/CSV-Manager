"""Panel settings API endpoints."""

from __future__ import annotations

from flask import request, session
from flask.views import MethodView

from csvm import constants
from csvm.exceptions import ConfigValidationError
from csvm.web.auth import SessionManager


class SettingsApiView(MethodView):
    """GET/PUT /api/settings - language, title and port information."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def get(self):
        app = self._ctx.application
        panel = app.config.panel
        return self._ctx.builder.ok(
            {
                "username": panel.username,
                "language": app.translator.code,
                "title": panel.title,
                "port": panel.port,
                "host": panel.host,
                "available_languages": constants.SUPPORTED_LANGUAGES,
            }
        )

    def put(self):
        app = self._ctx.application
        payload = request.get_json(silent=True) or {}
        if "title" in payload:
            title = str(payload["title"]).strip()[:80] or constants.APP_NAME
            app.config.set("panel.title", title)
        if "language" in payload:
            language = str(payload["language"])
            if language not in constants.SUPPORTED_LANGUAGES:
                raise ConfigValidationError(detail="unsupported language")
            app.set_language(language)
            session["lang"] = language
        return self._ctx.builder.ok(message_key="api.saved")


class CredentialsApiView(MethodView):
    """POST /api/settings/credentials - change admin username/password."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def post(self):
        app = self._ctx.application
        payload = request.get_json(silent=True) or {}
        username = str(payload.get("username", "")).strip()
        password = str(payload.get("password", ""))
        confirm = str(payload.get("confirm", ""))
        if not username or not password:
            raise ConfigValidationError(detail="username and password are required")
        if password != confirm:
            return self._ctx.builder.fail("errors.validation", status=400, detail="password mismatch")
        if len(password) < 8:
            raise ConfigValidationError(detail="password must be at least 8 characters")
        app.config.set_credentials(username, password)
        session.clear()
        session[SessionManager.USER_KEY] = username
        return self._ctx.builder.ok(message_key="api.credentials_updated")
