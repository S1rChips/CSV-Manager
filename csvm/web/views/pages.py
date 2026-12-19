"""Page views of the web panel (server rendered HTML)."""

from __future__ import annotations

from flask import redirect, render_template, request, url_for
from flask.views import MethodView

from csvm import constants
from csvm.web.auth import SessionManager, WebAuthenticator, login_required


class DashboardView(MethodView):
    """Main dashboard listing every managed server."""

    decorators = [login_required]

    def __init__(self, app_ctx) -> None:
        self._app = app_ctx

    def get(self):
        context = self._app.context.base("dashboard")
        servers = self._app.application.servers.list_servers()
        snapshot = self._app.application.sysinfo.snapshot().to_dict()
        jobs = self._app.application.servers.installation_jobs(limit=8)
        return render_template("dashboard.html", **context, servers=servers, snapshot=snapshot, jobs=jobs)


class LoginView(MethodView):
    """Login page and form handler."""

    def __init__(self, app_ctx) -> None:
        self._app = app_ctx

    def _sync_language(self) -> None:
        from flask import session

        lang = request.args.get("lang") or request.form.get("language")
        if lang in constants.SUPPORTED_LANGUAGES:
            session["lang"] = lang
        effective = session.get("lang") or self._app.application.config.panel.language
        self._app.application.translator.set_language(effective)

    def get(self):
        self._sync_language()
        if SessionManager.is_authenticated():
            return redirect(url_for("pages.dashboard"))
        context = self._app.context.base("")
        return render_template("login.html", **context)

    def post(self):
        self._sync_language()
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        authenticator = WebAuthenticator(
            self._app.application.config, self._app.application.rate_limiter
        )
        outcome = authenticator.login(username, password, request.remote_addr or "unknown")
        if outcome.ok:
            SessionManager.mark_authenticated(username)
            return redirect(url_for("pages.dashboard"))
        context = self._app.context.base("")
        if outcome.status == "locked":
            context["login_error"] = self._app.application.translator.t(
                "login.locked", seconds=outcome.retry_after
            )
        else:
            context["login_error"] = self._app.application.translator.t("login.invalid")
        return render_template("login.html", **context), 401


class LogoutView(MethodView):
    """Ends the current session."""

    def __init__(self, app_ctx) -> None:
        self._app = app_ctx

    def post(self):
        SessionManager.logout()
        return redirect(url_for("pages.login"))

    def get(self):
        return self.post()


class InstallPageView(MethodView):
    """New server registration and installation page."""

    decorators = [login_required]

    def __init__(self, app_ctx) -> None:
        self._app = app_ctx

    def get(self):
        context = self._app.context.base("install")
        return render_template(
            "install.html",
            **context,
            maps=constants.DEFAULT_MAPS,
            default_port=constants.CS2_DEFAULT_PORT,
            default_players=constants.CS2_DEFAULT_STARTUP_PLAYERS,
            steamcmd_available=self._app.application.steamcmd.available,
        )


class ServerDetailPage(MethodView):
    """Per server management page: console, config editor, settings."""

    decorators = [login_required]

    def __init__(self, app_ctx) -> None:
        self._app = app_ctx

    def get(self, server_id: str):
        servers = self._app.application.servers
        detail = servers.server_detail(server_id)
        launch = servers.launch_preview(server_id)
        config_files = self._app.application.files.config_files(server_id)
        context = self._app.context.base("dashboard")
        return render_template(
            "server.html",
            **context,
            server=detail,
            launch_command=" ".join(launch),
            config_files=config_files,
            maps=constants.DEFAULT_MAPS,
            console_heartbeat=constants.CONSOLE_STREAM_HEARTBEAT,
        )


class FilesPageView(MethodView):
    """File manager page."""

    decorators = [login_required]

    def __init__(self, app_ctx) -> None:
        self._app = app_ctx

    def get(self):
        context = self._app.context.base("files")
        servers = self._app.application.servers.list_servers()
        return render_template("files.html", **context, servers=servers)


class PluginsPageView(MethodView):
    """Plugin management page."""

    decorators = [login_required]

    def __init__(self, app_ctx) -> None:
        self._app = app_ctx

    def get(self):
        context = self._app.context.base("plugins")
        return render_template("plugins.html", **context)


class SettingsPageView(MethodView):
    """Panel settings page."""

    decorators = [login_required]

    def __init__(self, app_ctx) -> None:
        self._app = app_ctx

    def get(self):
        context = self._app.context.base("settings")
        panel = self._app.application.config.panel
        return render_template("settings.html", **context, panel=panel)


class SystemPageView(MethodView):
    """System information and systemd services page."""

    decorators = [login_required]

    def __init__(self, app_ctx) -> None:
        self._app = app_ctx

    def get(self):
        context = self._app.context.base("system")
        app = self._app.application
        snapshot = app.sysinfo.snapshot().to_dict()
        systemd = app.systemd
        panel_status = ""
        if systemd.available and systemd.is_root:
            panel_status = systemd.status_text(constants.PANEL_SERVICE_NAME)
        return render_template(
            "system.html",
            **context,
            snapshot=snapshot,
            systemd_available=systemd.available,
            systemd_root=systemd.is_root,
            panel_status=panel_status,
            panel_active=systemd.is_active(constants.PANEL_SERVICE_NAME) if systemd.available else False,
            servers=app.servers.list_servers(),
        )
