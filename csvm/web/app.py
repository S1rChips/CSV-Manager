"""The Flask based web panel (default port 9764)."""

from __future__ import annotations

import logging
import sys
from typing import Optional

from flask import Flask, render_template, request, session

from csvm import constants
from csvm.web.auth import CsrfTokenManager
from csvm.web.context import TemplateContext
from csvm.web.responses import ApiResponseBuilder, register_error_handlers
from csvm.web.views import register_views

log = logging.getLogger(__name__)


class PanelBundle:
    """Dependency bundle handed to every view class."""

    def __init__(self, application) -> None:
        self.application = application

    @property
    def translator(self):
        return self.application.translator

    @property
    def builder(self) -> ApiResponseBuilder:
        return ApiResponseBuilder(self.application.translator)

    @property
    def context(self) -> TemplateContext:
        return TemplateContext(self.application.translator, self.application.config)

    def version(self) -> str:
        from csvm.version import APP_VERSION

        return APP_VERSION


class WebPanel:
    """Builds and runs the administration web interface."""

    def __init__(self, application) -> None:
        self._application = application
        self._bundle = PanelBundle(application)
        self._flask: Optional[Flask] = None

    @property
    def application(self):
        """The owning :class:`Application` instance."""
        return self._application

    def create_app(self) -> Flask:
        """Create and configure the Flask application (idempotent)."""
        if self._flask is not None:
            return self._flask
        import pathlib

        web_root = pathlib.Path(__file__).resolve().parent
        app = Flask(
            constants.APP_ID,
            template_folder=str(web_root / "templates"),
            static_folder=str(web_root / "static"),
            static_url_path="/static",
        )
        app.config.update(
            SECRET_KEY=self._application.config.panel.secret_key,
            SESSION_COOKIE_HTTPONLY=True,
            SESSION_COOKIE_SAMESITE="Lax",
            PERMANENT_SESSION_LIFETIME=3600 * 12,
            MAX_CONTENT_LENGTH=constants.UPLOAD_MAX_BYTES + (2 * 1024 * 1024),
            JSON_SORT_KEYS=False,
        )
        self._register_template_helpers(app)
        self._register_request_guards(app)
        register_error_handlers(app, ApiResponseBuilder(self._application.translator))
        register_views(app, self._bundle)
        self._flask = app
        log.info("Web panel application created")
        return app

    def _register_template_helpers(self, app: Flask) -> None:
        """Jinja filters and globals."""
        translator = self._application.translator

        @app.template_filter("t")
        def translate(key: str, **kwargs) -> str:
            return translator.t(key, **kwargs)

        @app.template_filter("fmt_bytes")
        def fmt_bytes(value) -> str:
            try:
                size = float(value)
            except (TypeError, ValueError):
                return "-"
            units = ["B", "KB", "MB", "GB", "TB"]
            for unit in units:
                if size < 1024 or unit == units[-1]:
                    return f"{size:.0f} {unit}" if unit == "B" else f"{size:.1f} {unit}"
                size /= 1024
            return "-"

        @app.template_filter("fmt_duration")
        def fmt_duration(value) -> str:
            from csvm.utils.datetime_utils import UptimeFormatter

            return UptimeFormatter.format_seconds(value)

        @app.context_processor
        def inject_globals():
            return {"current_lang": translator.code}

    def _register_request_guards(self, app: Flask) -> None:
        """Language sync and CSRF enforcement."""

        @app.before_request
        def sync_language_and_csrf():
            translator = self._application.translator
            panel_language = self._application.config.panel.language
            translator.set_language(session.get("lang") or panel_language)
            if request.method in ("POST", "PUT", "PATCH", "DELETE") and request.path.startswith("/api/"):
                if request.path == "/api/login":
                    return None
                if not CsrfTokenManager.validate(request):
                    return (
                        {"ok": False, "message_key": "errors.csrf", "message": "CSRF"},
                        403,
                    )
            return None

        @app.after_request
        def security_headers(response):
            response.headers.setdefault("X-Content-Type-Options", "nosniff")
            response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
            response.headers.setdefault("Referrer-Policy", "same-origin")
            return response

    def create_server(self, host: Optional[str] = None, port: Optional[int] = None):
        """Create a production werkzeug server bound to ``host:port``."""
        from werkzeug.serving import make_server

        app = self.create_app()
        panel = self._application.config.panel
        host = host or panel.host or constants.DEFAULT_PANEL_HOST
        port = int(port or panel.port or constants.DEFAULT_PANEL_PORT)
        return make_server(host, port, app, threaded=True)

    def render_string(self, template: str, **ctx) -> str:
        """Render a template outside a request context (helper for tests)."""
        app = self.create_app()
        with app.test_request_context():
            return render_template(template, **ctx)

    def wsgi_app(self):
        """Expose a WSGI callable for external servers (gunicorn etc.)."""
        return self.create_app()
