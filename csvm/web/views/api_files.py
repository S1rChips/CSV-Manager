"""File manager API endpoints."""

from __future__ import annotations

import os

from flask import request, send_file
from flask.views import MethodView

from csvm.utils.validation import InputSanitizer


class FilesApiView(MethodView):
    """GET /api/servers/<id>/files?path= - list a directory."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def get(self, server_id: str):
        app = self._ctx.application
        app.servers.assert_exists(server_id)
        path = request.args.get("path", "")
        entries = app.files.list_files(server_id, path)
        crumbs = app.files.breadcrumbs(server_id, path)
        return self._ctx.builder.ok(
            {
                "path": path,
                "entries": [entry.to_dict() for entry in entries],
                "breadcrumbs": crumbs,
            }
        )


class FileOpsApiView(MethodView):
    """POST /api/servers/<id>/files/ops - mkdir/delete/rename/backup/extract."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def post(self, server_id: str):
        app = self._ctx.application
        app.servers.assert_exists(server_id)
        payload = request.get_json(silent=True) or {}
        op = str(payload.get("op", ""))
        path = str(payload.get("path", ""))
        if op == "mkdir":
            name = InputSanitizer.safe_filename(str(payload.get("name", "")))
            new_path = app.files.make_dir(server_id, path, name)
            return self._ctx.builder.ok(message_key="api.saved", data={"path": new_path})
        if op == "delete":
            app.files.delete(server_id, path)
            return self._ctx.builder.ok(message_key="api.saved")
        if op == "rename":
            new_name = InputSanitizer.safe_filename(str(payload.get("name", "")))
            new_path = app.files.rename(server_id, path, new_name)
            return self._ctx.builder.ok(message_key="api.saved", data={"path": new_path})
        if op == "backup":
            backup = app.files.backup_file(server_id, path)
            return self._ctx.builder.ok(message_key="api.saved", data={"path": backup})
        if op == "extract":
            dest = app.files.extract_archive(server_id, path)
            return self._ctx.builder.ok(message_key="api.saved", data={"path": dest})
        return self._ctx.builder.fail("errors.validation", status=400)


class FileContentApiView(MethodView):
    """GET/PUT /api/servers/<id>/file/content?path= - read and write."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def get(self, server_id: str):
        app = self._ctx.application
        app.servers.assert_exists(server_id)
        path = request.args.get("path", "")
        content = app.files.read_file(server_id, path)
        return self._ctx.builder.ok({"path": path, "content": content})

    def put(self, server_id: str):
        app = self._ctx.application
        app.servers.assert_exists(server_id)
        payload = request.get_json(silent=True) or {}
        path = str(payload.get("path", ""))
        content = str(payload.get("content", ""))
        app.files.write_file(server_id, path, content)
        return self._ctx.builder.ok(message_key="api.saved")


class FileDownloadApiView(MethodView):
    """GET /api/servers/<id>/file/download?path= - download one file."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def get(self, server_id: str):
        app = self._ctx.application
        app.servers.assert_exists(server_id)
        path = request.args.get("path", "")
        absolute, filename, _size = app.files.download_target(server_id, path)
        return send_file(absolute, as_attachment=True, download_name=filename)


class FileUploadApiView(MethodView):
    """POST /api/servers/<id>/file/upload - multipart upload."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def post(self, server_id: str):
        app = self._ctx.application
        app.servers.assert_exists(server_id)
        directory = request.form.get("path", "")
        upload = request.files.get("file")
        if upload is None or not upload.filename:
            return self._ctx.builder.fail("errors.validation", status=400)
        filename = os.path.basename(upload.filename)
        extract = request.form.get("extract", "") in ("1", "true", "yes")
        if extract:
            dest = app.files.extract_upload(server_id, directory, filename, upload.stream)
        else:
            dest, _written = app.files.upload(server_id, directory, filename, upload.stream)
        return self._ctx.builder.ok(message_key="api.uploaded", data={"path": dest})


class ServerArchiveApiView(MethodView):
    """GET /api/servers/<id>/archive - download the server as tar.gz."""

    def __init__(self, panel_ctx) -> None:
        self._ctx = panel_ctx

    def get(self, server_id: str):
        app = self._ctx.application
        app.servers.assert_exists(server_id)
        archive = app.files.server_archive(server_id)
        return send_file(
            archive,
            as_attachment=True,
            download_name=archive.name,
            mimetype="application/gzip",
        )
