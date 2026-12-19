"""Authentication, session and i18n API endpoints."""

from __future__ import annotations

from flask import request, session
from flask.views import MethodView

from csvm.web.auth import CsrfTokenManager, SessionManager, WebAuthenticator


class AuthApiView(MethodView):
    """POST /api/login - JSON login for scripts and the SPA parts."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def post(self):
        payload = request.get_json(silent=True) or {}
        username = str(payload.get("username", ""))
        password = str(payload.get("password", ""))
        authenticator = WebAuthenticator(
            self._ctx.application.config, self._ctx.application.rate_limiter
        )
        outcome = authenticator.login(username, password, request.remote_addr or "unknown")
        if outcome.ok:
            SessionManager.mark_authenticated(username)
            CsrfTokenManager.token()
            return self._ctx.builder.ok(message_key="api.logged_in", data={"username": username})
        if outcome.status == "locked":
            return self._ctx.builder.fail(
                "login.locked", status=429, detail=str(outcome.retry_after)
            )
        return self._ctx.builder.fail("errors.authentication", status=401)


class SessionApiView(MethodView):
    """GET /api/session - current session information."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def get(self):
        translator = self._ctx.application.translator
        return self._ctx.builder.ok(
            {
                "authenticated": SessionManager.is_authenticated(),
                "username": SessionManager.current_username(),
                "language": translator.code,
                "rtl": translator.is_rtl(),
                "csrf_token": CsrfTokenManager.token(),
                "version": self._ctx.version(),
            }
        )


class LocaleApiView(MethodView):
    """GET /api/i18n - full translation catalog for the current language."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def get(self):
        translator = self._ctx.application.translator
        return self._ctx.builder.ok(
            {
                "language": translator.code,
                "rtl": translator.is_rtl(),
                "catalog": translator.full_catalog(),
            }
        )

    def post(self):
        """Switch the session language."""
        payload = request.get_json(silent=True) or {}
        lang = str(payload.get("language", ""))
        if lang not in self._ctx.application.translator.available():
            return self._ctx.builder.fail("errors.validation", status=400)
        session["lang"] = lang
        self._ctx.application.translator.set_language(lang)
        return self._ctx.builder.ok(
            message_key="api.language_set", data={"language": lang}
        )
