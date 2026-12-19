"""View registration for the web panel."""

from __future__ import annotations

from flask import Blueprint

from csvm.web.views import (
    api_core,
    api_files,
    api_plugins,
    api_servers,
    api_settings,
    api_system,
    pages,
)


def register_views(app, panel_ctx) -> None:
    """Attach every page and API route to the Flask app."""
    pages_bp = Blueprint("pages", __name__)
    api_bp = Blueprint("api", __name__, url_prefix="/api")

    # -- pages -----------------------------------------------------------------
    pages_bp.add_url_rule("/", view_func=pages.DashboardView.as_view("dashboard", panel_ctx))
    pages_bp.add_url_rule("/login", view_func=pages.LoginView.as_view("login", panel_ctx))
    pages_bp.add_url_rule("/logout", view_func=pages.LogoutView.as_view("logout", panel_ctx))
    pages_bp.add_url_rule("/install", view_func=pages.InstallPageView.as_view("install", panel_ctx))
    pages_bp.add_url_rule(
        "/servers/<server_id>", view_func=pages.ServerDetailPage.as_view("server_detail", panel_ctx)
    )
    pages_bp.add_url_rule("/files", view_func=pages.FilesPageView.as_view("files", panel_ctx))
    pages_bp.add_url_rule("/plugins", view_func=pages.PluginsPageView.as_view("plugins", panel_ctx))
    pages_bp.add_url_rule("/settings", view_func=pages.SettingsPageView.as_view("settings", panel_ctx))
    pages_bp.add_url_rule("/system", view_func=pages.SystemPageView.as_view("system", panel_ctx))

    # -- core API -----------------------------------------------------------------
    api_bp.add_url_rule("/login", view_func=api_core.AuthApiView.as_view("api_login", panel_ctx))
    api_bp.add_url_rule("/session", view_func=api_core.SessionApiView.as_view("api_session", panel_ctx))
    api_bp.add_url_rule("/i18n", view_func=api_core.LocaleApiView.as_view("api_i18n", panel_ctx))

    # -- servers -----------------------------------------------------------------
    api_bp.add_url_rule("/servers", view_func=api_servers.ServersApiView.as_view("api_servers", panel_ctx))
    api_bp.add_url_rule(
        "/servers/<server_id>",
        view_func=api_servers.ServerDetailApiView.as_view("api_server_detail", panel_ctx),
    )
    api_bp.add_url_rule(
        "/servers/<server_id>/config",
        view_func=api_servers.ServerConfigApiView.as_view("api_server_config", panel_ctx),
    )
    api_bp.add_url_rule(
        "/servers/<server_id>/actions",
        view_func=api_servers.ServerActionsApiView.as_view("api_server_actions", panel_ctx),
    )
    api_bp.add_url_rule(
        "/servers/<server_id>/install",
        view_func=api_servers.InstallApiView.as_view("api_server_install", panel_ctx),
    )
    api_bp.add_url_rule(
        "/install/jobs",
        view_func=api_servers.InstallApiView.as_view("api_install_jobs", panel_ctx),
    )
    api_bp.add_url_rule(
        "/servers/<server_id>/console",
        view_func=api_servers.ConsoleApiView.as_view("api_console", panel_ctx),
    )
    api_bp.add_url_rule(
        "/servers/<server_id>/console/stream",
        view_func=api_servers.ConsoleStreamView.as_view("api_console_stream", panel_ctx),
    )

    # -- files -----------------------------------------------------------------
    api_bp.add_url_rule(
        "/servers/<server_id>/files",
        view_func=api_files.FilesApiView.as_view("api_files", panel_ctx),
    )
    api_bp.add_url_rule(
        "/servers/<server_id>/files/ops",
        view_func=api_files.FileOpsApiView.as_view("api_file_ops", panel_ctx),
    )
    api_bp.add_url_rule(
        "/servers/<server_id>/file/content",
        view_func=api_files.FileContentApiView.as_view("api_file_content", panel_ctx),
    )
    api_bp.add_url_rule(
        "/servers/<server_id>/file/download",
        view_func=api_files.FileDownloadApiView.as_view("api_file_download", panel_ctx),
    )
    api_bp.add_url_rule(
        "/servers/<server_id>/file/upload",
        view_func=api_files.FileUploadApiView.as_view("api_file_upload", panel_ctx),
    )
    api_bp.add_url_rule(
        "/servers/<server_id>/archive",
        view_func=api_files.ServerArchiveApiView.as_view("api_server_archive", panel_ctx),
    )

    # -- plugins -----------------------------------------------------------------
    api_bp.add_url_rule("/plugins", view_func=api_plugins.PluginsApiView.as_view("api_plugins", panel_ctx))
    api_bp.add_url_rule(
        "/plugins/store", view_func=api_plugins.PluginStoreApiView.as_view("api_plugin_store", panel_ctx)
    )
    api_bp.add_url_rule(
        "/plugins/install", view_func=api_plugins.PluginInstallApiView.as_view("api_plugin_install", panel_ctx)
    )
    api_bp.add_url_rule(
        "/plugins/<name>", view_func=api_plugins.PluginToggleApiView.as_view("api_plugin_toggle", panel_ctx)
    )
    api_bp.add_url_rule(
        "/plugins/<name>", view_func=api_plugins.PluginDeleteApiView.as_view("api_plugin_delete", panel_ctx)
    )

    # -- system and settings ---------------------------------------------------------
    api_bp.add_url_rule("/system/info", view_func=api_system.SystemApiView.as_view("api_system", panel_ctx))
    api_bp.add_url_rule(
        "/system/service", view_func=api_system.ServiceApiView.as_view("api_service", panel_ctx)
    )
    api_bp.add_url_rule("/settings", view_func=api_settings.SettingsApiView.as_view("api_settings", panel_ctx))
    api_bp.add_url_rule(
        "/settings/credentials",
        view_func=api_settings.CredentialsApiView.as_view("api_credentials", panel_ctx),
    )

    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp)
