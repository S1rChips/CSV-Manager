"""Plugin management API endpoints."""

from __future__ import annotations

from flask import request
from flask.views import MethodView

from csvm.exceptions import PluginNotFoundError
from csvm.utils.validation import InputSanitizer


class PluginsApiView(MethodView):
    """GET /api/plugins - installed plugins."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def get(self):
        registry = self._ctx.application.plugins
        return self._ctx.builder.ok({"plugins": registry.list()})


class PluginStoreApiView(MethodView):
    """GET /api/plugins/store - remote catalog entries."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def get(self):
        store = self._ctx.application.plugin_store
        catalog = store.fetch()
        query = request.args.get("q", "")
        entries = store.search(catalog.entries, query)
        installed = set(self._ctx.application.plugins.installed_names())
        payload = []
        for entry in entries:
            item = entry.to_dict()
            item["installed"] = entry.name in installed
            payload.append(item)
        return self._ctx.builder.ok({"entries": payload, "fetched_at": catalog.fetched_at})


class PluginInstallApiView(MethodView):
    """POST /api/plugins/install - install by store name or direct URL."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def post(self):
        app = self._ctx.application
        payload = request.get_json(silent=True) or {}
        url = str(payload.get("url", "")).strip()
        name = InputSanitizer.clean_text(str(payload.get("name", "")), max_len=64)
        if url:
            installed = app.plugin_installer.install_from_url(url)
            return self._ctx.builder.ok(message_key="api.installed", data={"name": installed})
        if name:
            store = app.plugin_store
            catalog = store.fetch()
            entry = next((e for e in catalog.entries if e.name == name), None)
            if entry is None:
                raise PluginNotFoundError(detail=name)
            installed = app.plugin_installer.install_from_url(entry.download_url)
            return self._ctx.builder.ok(message_key="api.installed", data={"name": installed})
        return self._ctx.builder.fail("errors.validation", status=400)


class PluginToggleApiView(MethodView):
    """POST /api/plugins/<name> - enable or disable a plugin."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def post(self, name: str):
        registry = self._ctx.application.plugins
        payload = request.get_json(silent=True) or {}
        enabled = bool(payload.get("enabled", True))
        if enabled:
            registry.enable(name)
            return self._ctx.builder.ok(message_key="api.enabled", data={"name": name})
        registry.disable(name)
        return self._ctx.builder.ok(message_key="api.disabled", data={"name": name})


class PluginDeleteApiView(MethodView):
    """DELETE /api/plugins/<name> - uninstall a plugin."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def delete(self, name: str):
        self._ctx.application.plugin_installer.uninstall(name)
        return self._ctx.builder.ok(message_key="api.uninstalled", data={"name": name})
