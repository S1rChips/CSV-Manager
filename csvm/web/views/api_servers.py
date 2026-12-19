"""Server management API endpoints."""

from __future__ import annotations

import json
import threading
import time

from flask import Response, request, stream_with_context
from flask.views import MethodView

from csvm import constants
from csvm.steam.installer import InstallStage
from csvm.utils.validation import Validator


class ServersApiView(MethodView):
    """GET /api/servers - list; POST /api/servers - create."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def get(self):
        servers = self._ctx.application.servers
        return self._ctx.builder.ok(
            {"servers": servers.list_servers(), "maps": constants.DEFAULT_MAPS}
        )

    def post(self):
        payload = request.get_json(silent=True) or {}
        config = self._ctx.application.servers.create_server(payload)
        return self._ctx.builder.ok(
            message_key="api.created", data=config.redacted(), status=201
        )


class ServerDetailApiView(MethodView):
    """GET /api/servers/<id> - detail; DELETE - delete server."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def get(self, server_id: str):
        servers = self._ctx.application.servers
        servers.assert_exists(server_id)
        return self._ctx.builder.ok(servers.server_detail(server_id))

    def delete(self, server_id: str):
        servers = self._ctx.application.servers
        servers.assert_exists(server_id)
        servers.delete_server(server_id, remove_files=True)
        return self._ctx.builder.ok(message_key="api.deleted")


class ServerConfigApiView(MethodView):
    """GET/PUT /api/servers/<id>/config - runtime launch settings."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def get(self, server_id: str):
        servers = self._ctx.application.servers
        config = servers.assert_exists(server_id)
        return self._ctx.builder.ok(
            {"config": config.to_dict(), "maps": constants.DEFAULT_MAPS}
        )

    def put(self, server_id: str):
        servers = self._ctx.application.servers
        servers.assert_exists(server_id)
        payload = request.get_json(silent=True) or {}
        changes = {k: payload[k] for k in payload if k in servers_configurable()}
        if not changes:
            return self._ctx.builder.fail("errors.validation", status=400)
        config = servers._registry.patch(server_id, **changes)  # noqa: SLF001
        return self._ctx.builder.ok(message_key="api.saved", data=config.redacted())


def servers_configurable():
    """Fields allowed through the settings endpoint."""
    from csvm.servers.manager import CONFIGURABLE_FIELDS

    return CONFIGURABLE_FIELDS


class ServerActionsApiView(MethodView):
    """POST /api/servers/<id>/actions - start/stop/restart/update."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def post(self, server_id: str):
        app = self._ctx.application
        servers = app.servers
        servers.assert_exists(server_id)
        payload = request.get_json(silent=True) or {}
        action = str(payload.get("action", ""))
        if action == "start":
            servers.start_server(server_id)
            return self._ctx.builder.ok(message_key="api.started")
        if action == "stop":
            servers.stop_server(server_id)
            return self._ctx.builder.ok(message_key="api.stopped")
        if action == "restart":
            servers.restart_server(server_id)
            return self._ctx.builder.ok(message_key="api.restarted")
        if action == "update":
            self._start_update(server_id)
            return self._ctx.builder.ok(message_key="api.update_started")
        return self._ctx.builder.fail("errors.validation", status=400)

    def _start_update(self, server_id: str) -> None:
        """Run the update in a background thread with progress tracking."""
        app = self._ctx.application
        installer = app.installer
        job = installer.jobs.create(server_id, validate=False)
        servers = app.servers

        def run() -> None:
            try:
                servers.update_server(
                    server_id,
                    progress_cb=lambda percent, stage: self._progress(job, percent, stage),
                )
                job.stage = InstallStage.DONE
                job.percent = 100.0
            except Exception as exc:  # noqa: BLE001 - report in the job
                job.stage = InstallStage.FAILED
                job.error = str(exc)

        job.stage = InstallStage.DOWNLOADING
        threading.Thread(target=run, name=f"update-{server_id}", daemon=True).start()

    @staticmethod
    def _progress(job, percent: float, stage: str) -> None:
        job.percent = percent
        job.message = stage
        job.stage = InstallStage.VALIDATING if stage == "validating" else InstallStage.DOWNLOADING


class InstallApiView(MethodView):
    """POST /api/servers/<id>/install - start install; GET /api/install/jobs."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def post(self, server_id: str):
        servers = self._ctx.application.servers
        servers.assert_exists(server_id)
        payload = request.get_json(silent=True) or {}
        validate = bool(payload.get("validate", False))
        job = servers.install_server(server_id, validate=validate, background=True)
        return self._ctx.builder.ok(message_key="api.install_started", data=job, status=202)

    def get(self, server_id: str = ""):
        """List recent installation and update jobs."""
        jobs = self._ctx.application.servers.installation_jobs(limit=20)
        return self._ctx.builder.ok({"jobs": jobs})


class ConsoleApiView(MethodView):
    """GET/POST /api/servers/<id>/console - poll output, send RCON."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def get(self, server_id: str):
        servers = self._ctx.application.servers
        servers.assert_exists(server_id)
        try:
            after = int(request.args.get("after", 0))
        except ValueError:
            after = 0
        tail = request.args.get("tail", "")
        lines = servers.console_lines(server_id, after=after, tail=int(tail) if tail.isdigit() else 0)
        return self._ctx.builder.ok(
            {"lines": lines, "running": servers._supervisor.is_running(server_id)}
        )

    def post(self, server_id: str):
        payload = request.get_json(silent=True) or {}
        command = str(payload.get("command", "")).strip()
        if not command:
            return self._ctx.builder.fail("errors.validation", status=400)
        response = self._ctx.application.servers.send_rcon(server_id, command)
        return self._ctx.builder.ok(
            message_key="api.command_sent", data={"response": response}
        )


class ConsoleStreamView(MethodView):
    """GET /api/servers/<id>/console/stream - Server-Sent Events console."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def get(self, server_id: str):
        servers = self._ctx.application.servers
        servers.assert_exists(server_id)
        try:
            after = int(request.args.get("after", 0))
        except ValueError:
            after = 0
        interval = constants.CONSOLE_STREAM_INTERVAL
        heartbeat_every = int(constants.CONSOLE_STREAM_HEARTBEAT / interval)
        app = self._ctx.application

        def generate():
            yield "retry: 3000\n\n"
            marker = after
            idle_loops = 0
            loops = 0
            deadline = time.monotonic() + 1800
            while time.monotonic() < deadline:
                lines = servers.console_lines(server_id, after=marker)
                if lines:
                    idle_loops = 0
                    for line in lines:
                        marker = line["seq"]
                        yield f"data: {json.dumps(line, ensure_ascii=False)}\n\n"
                else:
                    idle_loops += 1
                    if idle_loops % heartbeat_every == 0:
                        yield ": keepalive\n\n"
                loops += 1
                time.sleep(interval)

        response = Response(
            stream_with_context(generate()),
            mimetype="text/event-stream",
            headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
        )
        return response


def validate_server_id(server_id: str) -> str:
    """Validate a server id path argument."""
    return Validator.require_slug(server_id, "server_id")
