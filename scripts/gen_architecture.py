"""Generates ARCHITECTURE.md with the exact class inventory."""

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "ARCHITECTURE.md"

SECTIONS = [
    ("csvm/exceptions.py", "typed exception hierarchy, all derived from ``CSVMError`` with translated ``message_key`` values"),
    ("csvm/version.py", "version metadata"),
    ("csvm/utils/", "shared utilities"),
    ("csvm/core/", "application framework"),
    ("csvm/steam/", "SteamCMD integration"),
    ("csvm/servers/", "server domain"),
    ("csvm/files/", "file management"),
    ("csvm/plugins/", "plugin subsystem"),
    ("csvm/i18n/", "internationalisation"),
    ("csvm/system/", "system integration"),
    ("csvm/web/", "web panel"),
    ("csvm/cli/", "command line interface"),
]


def classes_in(path: pathlib.Path) -> list:
    text = path.read_text(encoding="utf-8")
    names = []
    for match in re.finditer(r"^class\s+([A-Za-z_][A-Za-z0-9_]*)[^\n]*:\s*$", text, re.M):
        names.append(match.group(1))
    return names


def main() -> int:
    lines = [
        "# CSV Manager Architecture",
        "",
        "The application is a strictly multi-class Python package: every behaviour lives in",
        "a named class inside one of eleven sub-packages. Below is the complete, generated",
        "class inventory of the current release.",
        "",
        "## Module map",
        "",
        "| Package | Responsibility |",
        "| --- | --- |",
        "| `csvm/core` | Composition root, configuration, events, security, paths, DI registry |",
        "| `csvm/steam` | SteamCMD acquisition, CS2 install/update/uninstall, validation, ACF manifests |",
        "| `csvm/servers` | Server models, registry, process supervision, lifecycle, console, RCON |",
        "| `csvm/files` | File browsing, editing with backups, uploads/downloads, archives |",
        "| `csvm/plugins` | Plugin base classes, loader, registry, installer, remote store |",
        "| `csvm/i18n` | Translator, locale catalogs (English + Persian), formatters |",
        "| `csvm/system` | systemd units and control, host metrics, port checks, dependency checks |",
        "| `csvm/web` | Flask panel: page views, JSON API, auth/CSRF, yellow theme frontend |",
        "| `csvm/cli` | Argument parsing and all CLI commands |",
        "| `csvm/utils` | Process runner, parsers, retry, validation, formatting |",
        "| `csvm/exceptions` | The full typed error hierarchy |",
        "",
        "## Runtime flow",
        "",
        "1. `Application` resolves the base directory, loads `config.json`, configures logging,",
        "   the event bus and a lazy `ServiceRegistry`.",
        "2. The web panel (`WebPanel`) builds a Flask app with page views and a JSON API;",
        "   every mutating API call requires a CSRF token and an authenticated session.",
        "3. `ServerManager` orchestrates `ServerRegistry` (persistence), `ServerLifecycle`",
        "   (state transitions), `ProcessSupervisor` (child processes and console capture)",
        "   and the Steam modules for installation and updates.",
        "4. `FileManager` jails all panel file operations inside each server directory",
        "   through `PathSafety`.",
        "5. `PluginRegistry` discovers, loads and toggles plugins; `PluginStore` fetches the",
        "   remote catalog for one click installation.",
        "6. `SystemdServiceManager` writes unit files and controls services via `systemctl`.",
        "",
        "## Class inventory",
        "",
    ]

    total = 0
    for key, description in SECTIONS:
        if key.endswith(".py"):
            paths = [ROOT / key]
        else:
            base = ROOT / key.rstrip("/")
            paths = sorted(base.rglob("*.py")) if base.is_dir() else []
        names = []
        for path in paths:
            if path.exists():
                names.extend(classes_in(path))
        total += len(names)
        lines.append(f"### `{key}` - {description}")
        lines.append("")
        if names:
            for name in names:
                lines.append(f"- `{name}`")
        else:
            lines.append("- (constants only, no classes)")
        lines.append("")

    for index, line in enumerate(lines):
        if line == "## Class inventory":
            lines[index] = f"## Class inventory - {total} classes in total"
            break

    lines += [
        "## API surface",
        "",
        "Pages: `/` (dashboard), `/login`, `/install`, `/servers/<id>`, `/files`, `/plugins`, `/settings`, `/system`.",
        "",
        "JSON API (all mutations require the `X-CSRF-Token` header):",
        "",
    ]
    for route in [
        "POST /api/login, GET /api/session, GET|POST /api/i18n",
        "GET|POST /api/servers, GET|DELETE /api/servers/<id>, GET|PUT /api/servers/<id>/config",
        "POST /api/servers/<id>/actions (start|stop|restart|update)",
        "POST /api/servers/<id>/install, GET /api/install/jobs",
        "GET|POST /api/servers/<id>/console, GET /api/servers/<id>/console/stream (SSE)",
        "GET /api/servers/<id>/files, POST /api/servers/<id>/files/ops (mkdir|delete|rename|backup|extract)",
        "GET|PUT /api/servers/<id>/file/content, GET /api/servers/<id>/file/download, POST /api/servers/<id>/file/upload",
        "GET /api/servers/<id>/archive (tar.gz of the whole server)",
        "GET /api/plugins, GET /api/plugins/store, POST /api/plugins/install, POST|DELETE /api/plugins/<name>",
        "GET /api/system/info, POST /api/system/service (panel and per server units)",
        "GET|PUT /api/settings, POST /api/settings/credentials",
    ]:
        lines.append(f"- `{route}`")
    lines.append("")

    OUT.write_text("\n".join(lines), encoding="utf-8")
    print(f"ARCHITECTURE.md written with {total} classes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
