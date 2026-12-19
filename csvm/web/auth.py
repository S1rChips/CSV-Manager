"""Authentication, sessions and CSRF protection for the web panel."""

from __future__ import annotations

import functools
import secrets
from dataclasses import dataclass
from typing import Optional

from flask import redirect, request, session, url_for
from werkzeug.wrappers import Response

from csvm.core.security import LoginRateLimiter


@dataclass
class LoginOutcome:
    """Result of one login attempt."""

    status: str  # "ok" | "invalid" | "locked"
    retry_after: int = 0

    @property
    def ok(self) -> bool:
        """Whether the login succeeded."""
        return self.status == "ok"


class CsrfTokenManager:
    """Issues and validates per session CSRF tokens."""

    FIELD = "_csvm_csrf"

    @staticmethod
    def token() -> str:
        """Return the current session token, creating one when missing."""
        token = session.get(CsrfTokenManager.FIELD)
        if not token:
            token = secrets.token_urlsafe(24)
            session[CsrfTokenManager.FIELD] = token
        return token

    @staticmethod
    def validate(request) -> bool:
        """Compare the header or form token with the session token."""
        expected = session.get(CsrfTokenManager.FIELD)
        supplied = request.headers.get("X-CSRF-Token") or request.form.get("_csrf")
        return bool(expected) and bool(supplied) and secrets.compare_digest(expected, supplied)


class WebAuthenticator:
    """Credential verification with brute force protection."""

    def __init__(self, config, rate_limiter: LoginRateLimiter) -> None:
        self._config = config
        self._limiter = rate_limiter

    def login(self, username: str, password: str, client_ip: str) -> LoginOutcome:
        """Verify credentials; returns a :class:`LoginOutcome`."""
        locked = self._limiter.is_locked(client_ip)
        if locked is not None:
            return LoginOutcome(status="locked", retry_after=locked)
        if self._config.verify_credentials(username, password):
            self._limiter.reset(client_ip)
            return LoginOutcome(status="ok")
        self._limiter.record_failure(client_ip)
        return LoginOutcome(status="invalid")


class SessionManager:
    """Small helper around Flask's signed session cookie."""

    USER_KEY = "_csvm_user"

    @staticmethod
    def mark_authenticated(username: str) -> None:
        """Store the authenticated user in the session."""
        session.clear()
        session.permanent = True
        session[SessionManager.USER_KEY] = username

    @staticmethod
    def is_authenticated() -> bool:
        """Whether the current request belongs to an authenticated session."""
        return SessionManager.USER_KEY in session

    @staticmethod
    def current_username() -> str:
        """The signed in user name or an empty string."""
        return session.get(SessionManager.USER_KEY, "")

    @staticmethod
    def logout() -> None:
        """Drop the session entirely."""
        session.clear()


def login_required(view):
    """Protect a view; API routes get JSON 401, pages get a redirect."""

    @functools.wraps(view)
    def wrapper(*args, **kwargs):
        if SessionManager.is_authenticated():
            return view(*args, **kwargs)
        if request.path.startswith("/api/"):
            return {"ok": False, "message_key": "errors.session"}, 401
        return redirect(url_for("pages.login"))

    return wrapper
