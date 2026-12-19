"""System information and systemd service API endpoints."""

from __future__ import annotations

from flask import request
from flask.views import MethodView

from csvm import constants
from csvm.system.deps import DependencyChecker


class SystemApiView(MethodView):
    """GET /api/system/info - host snapshot and dependencies."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def get(self):
        app = self._ctx.application
        snapshot = app.sysinfo.snapshot().to_dict()
        dependencies = [d.to_dict() for d in DependencyChecker().check_all()]
        return self._ctx.builder.ok(
            {
                "snapshot": snapshot,
                "dependencies": dependencies,
                "panel_port": app.config.panel.port,
                "base_dir": str(app.paths.base_dir),
            }
        )


class ServiceApiView(MethodView):
    """POST /api/system/service - manage systemd units for panel and servers."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def post(self):
        app = self._ctx.application
        payload = request.get_json(silent=True) or {}
        target = str(payload.get("target", "panel"))
        action = str(payload.get("action", ""))
        server_id = str(payload.get("server_id", ""))
        if not app.systemd.available:
            return self._ctx.builder.fail("errors.systemd", status=400, detail="systemd unavailable")
        if not app.systemd.is_root:
            return self._ctx.builder.fail("errors.systemd", status=403, detail="root required")
        if target == "panel":
            return self._handle_panel(action)
        if target == "server":
            if not server_id:
                return self._ctx.builder.fail("errors.validation", status=400)
            return self._handle_server(server_id, action)
        return self._ctx.builder.fail("errors.validation", status=400)

    def _handle_panel(self, action: str):
        app = self._ctx.application
        systemd = app.systemd
        name = constants.PANEL_SERVICE_NAME
        if action == "install":
            import sys

            systemd.install_panel_unit(sys.executable, app.paths.base_dir)
            return self._ctx.builder.ok(message_key="api.unit_created", data={"service": name})
        if action == "remove":
            systemd.remove_unit(name)
            return self._ctx.builder.ok(message_key="api.unit_removed", data={"service": name})
        if action == "start":
            systemd.start(name)
            return self._ctx.builder.ok(message_key="api.saved")
        if action == "stop":
            systemd.stop(name)
            return self._ctx.builder.ok(message_key="api.saved")
        if action == "restart":
            systemd.restart(name)
            return self._ctx.builder.ok(message_key="api.saved")
        if action == "status":
            return self._ctx.builder.ok(
                {
                    "active": systemd.is_active(name),
                    "status": systemd.status_text(name),
                }
            )
        return self._ctx.builder.fail("errors.validation", status=400)

    def _handle_server(self, server_id: str, action: str):
        app = self._ctx.application
        systemd = app.systemd
        name = f"{constants.SERVER_SERVICE_PREFIX}-{server_id}"
        if action == "install":
            launch = app.servers.launch_preview(server_id)
            systemd.install_server_unit(server_id, " ".join(_quoted(launch)))
            return self._ctx.builder.ok(message_key="api.unit_created", data={"service": name})
        if action == "remove":
            systemd.remove_unit(name)
            return self._ctx.builder.ok(message_key="api.unit_removed", data={"service": name})
        if action == "start":
            systemd.start(name)
            return self._ctx.builder.ok(message_key="api.saved")
        if action == "stop":
            systemd.stop(name)
            return self._ctx.builder.ok(message_key="api.saved")
        if action == "status":
            return self._ctx.builder.ok(
                {
                    "active": systemd.is_active(name),
                    "status": systemd.status_text(name),
                }
            )
        return self._ctx.builder.fail("errors.validation", status=400)


def _quoted(parts: list) -> list:
    """Wrap arguments containing spaces in shell quotes for the unit file."""
    import shlex

    return [shlex.quote(str(p)) for p in parts]
