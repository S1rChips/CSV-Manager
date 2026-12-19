"""JSON response building and central error handling for the API."""

from __future__ import annotations

import logging

from flask import jsonify
from werkzeug.exceptions import HTTPException

from csvm.exceptions import (
    AuthenticationError,
    AuthorizationError,
    CSVMError,
    PathTraversalError,
    PortInUseError,
    ServerNotFoundError,
    SessionError,
    ValidationError,
)

log = logging.getLogger(__name__)


class ApiResponseBuilder:
    """Uniform JSON envelope for every API endpoint."""

    def __init__(self, translator) -> None:
        self._t = translator

    def ok(self, data=None, message_key: str | None = None, status: int = 200):
        """Build a success response with optional payload and message."""
        payload = {"ok": True}
        if message_key:
            payload["message_key"] = message_key
            payload["message"] = self._t.t(message_key)
        if data is not None:
            payload["data"] = data
        return jsonify(payload), status

    def fail(self, message_key: str, status: int = 400, detail: str | None = None):
        """Build an error response using a translation key."""
        payload = {
            "ok": False,
            "message_key": message_key,
            "message": self._t.t(message_key),
        }
        if detail:
            payload["detail"] = detail[:400]
        return jsonify(payload), status


# Maps exception classes to HTTP status codes.
STATUS_MAP = [
    (ServerNotFoundError, 404),
    (PathTraversalError, 403),
    (ValidationError, 400),
    (PortInUseError, 409),
    (AuthenticationError, 401),
    (AuthorizationError, 403),
    (SessionError, 401),
]


def http_status_for(error: CSVMError) -> int:
    """Best matching HTTP status for a CSVMError subclass."""
    for cls, status in STATUS_MAP:
        if isinstance(error, cls):
            return status
    return 400


def register_error_handlers(app, builder: ApiResponseBuilder) -> None:
    """Attach typed error handling to the Flask app."""

    @app.errorhandler(CSVMError)
    def handle_csvm_error(error: CSVMError):
        status = http_status_for(error)
        log.warning("API error %s: %s (%s)", status, error.message_key, error)
        payload = {
            "ok": False,
            "message_key": error.message_key,
            "message": builder._t.t(error.message_key),
        }
        if error.detail:
            payload["detail"] = str(error.detail)[:400]
        return jsonify(payload), status

    @app.errorhandler(404)
    def handle_404(_error):
        if request_wants_json():
            return jsonify({"ok": False, "message_key": "errors.not_found"}), 404
        from flask import render_template

        return render_template("error.html", code=404, title_key="errors.not_found"), 404

    @app.errorhandler(405)
    def handle_405(_error):
        return jsonify({"ok": False, "message_key": "errors.method_not_allowed"}), 405

    @app.errorhandler(HTTPException)
    def handle_http(error: HTTPException):
        if request_wants_json():
            return (
                jsonify({"ok": False, "message_key": "errors.server_error", "detail": error.description}),
                error.code or 500,
            )
        return error

    @app.errorhandler(Exception)
    def handle_unexpected(error: Exception):
        log.exception("Unhandled exception")
        if request_wants_json():
            return jsonify({"ok": False, "message_key": "errors.server_error"}), 500
        from flask import render_template

        return render_template("error.html", code=500, title_key="errors.server_error"), 500


def request_wants_json() -> bool:
    """Whether the current request should receive a JSON error body."""
    from flask import request

    return request.path.startswith("/api/") or (
        request.accept_mimetypes.best == "application/json"
    )
