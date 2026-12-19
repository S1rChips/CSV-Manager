"""CLI commands of CSV Manager."""

from __future__ import annotations

import argparse
import sys
import threading
import time
from typing import List, Optional

from csvm import constants
from csvm.steam.installer import InstallStage


class Command:
    """Base class for all CLI commands."""

    name = "command"
    help_text = "base command"

    def add_arguments(self, parser: argparse.ArgumentParser) -> None:
        """Register command specific arguments."""

    def run(self, application, args: argparse.Namespace) -> int:
        """Execute the command; returns the process exit code."""
        raise NotImplementedError


class VersionCommand(Command):
    """Print the application version."""

    name = "version"
    help_text = "show version information"

    def run(self, application, args) -> int:
        print(f"{constants.APP_NAME} {application.version}")
        return 0


class ServeCommand(Command):
    """Run the web panel (blocking)."""

    name = "serve"
    help_text = "start the web management panel"

    def add_arguments(self, parser) -> None:
        parser.add_argument("--host", default=None, help="bind address (default from config)")
        parser.add_argument("--port", type=int, default=None, help="bind port (default 9764)")

    def run(self, application, args) -> int:
        try:
            application.run_web(args.host, args.port)
        except KeyboardInterrupt:
            application.shutdown()
        return 0


class InitCommand(Command):
    """Initialise configuration; used by the installer non-interactively."""

    name = "init"
    help_text = "create configuration and admin credentials"

    def add_arguments(self, parser) -> None:
        parser.add_argument("--username", default="admin")
        parser.add_argument("--password", required=True)
        parser.add_argument("--port", type=int, default=constants.DEFAULT_PANEL_PORT)
        parser.add_argument("--language", default=constants.DEFAULT_LANGUAGE, choices=constants.SUPPORTED_LANGUAGES)
        parser.add_argument("--title", default=constants.APP_NAME)

    def run(self, application, args) -> int:
        application.config.set_credentials(args.username, args.password)
        application.config.set("panel.port", args.port)
        application.config.set("panel.language", args.language)
        application.config.set("panel.title", args.title)
        print(f"Configuration written to {application.config.file}")
        print(f"Panel will run on port {args.port}; sign in as '{args.username}'.")
        return 0


class ListServersCommand(Command):
    """List registered servers."""

    name = "list"
    help_text = "list registered servers"

    def run(self, application, args) -> int:
        servers = application.servers.list_servers()
        if not servers:
            print("No servers registered.")
            return 0
        header = f"{'ID':<20} {'NAME':<28} {'PORT':<7} {'STATE':<14} {'PID':<8}"
        print(header)
        print("-" * len(header))
        for server in servers:
            pid = str(server["pid"] or "-")
            print(
                f"{server['id']:<20} {server['name']:<28} {server['port']:<7} "
                f"{server['state']:<14} {pid:<8}"
            )
        return 0


class InstallCommand(Command):
    """Install CS2 files for a registered server (foreground)."""

    name = "install"
    help_text = "download and install CS2 dedicated server files"

    def add_arguments(self, parser) -> None:
        parser.add_argument("server_id", help="registered server id")
        parser.add_argument("--no-validate", action="store_true", help="skip file validation")

    def run(self, application, args) -> int:
        job = application.servers.install_server(
            args.server_id, validate=not args.no_validate, background=True
        )
        print(f"Installation job {job['job_id']} started for server '{args.server_id}'.")
        last_stage = None
        while True:
            current = application.installer.jobs.get(job["job_id"])
            if current is None:
                break
            if current.stage is not last_stage:
                print(f"[{current.percent:5.1f}%] {current.stage.value}")
                last_stage = current.stage
            if current.stage.finished:
                if current.stage is InstallStage.FAILED:
                    print(f"Installation failed: {current.error}")
                    return 1
                print("Installation finished successfully.")
                return 0
            time.sleep(1.0)


class StartCommand(Command):
    """Start a server."""

    name = "start"
    help_text = "start a registered server"

    def add_arguments(self, parser) -> None:
        parser.add_argument("server_id")

    def run(self, application, args) -> int:
        server = application.servers.start_server(args.server_id)
        print(f"Server '{args.server_id}' started (pid {server.pid}).")
        return 0


class StopCommand(Command):
    """Stop a server."""

    name = "stop"
    help_text = "stop a running server"

    def add_arguments(self, parser) -> None:
        parser.add_argument("server_id")

    def run(self, application, args) -> int:
        application.servers.stop_server(args.server_id)
        print(f"Server '{args.server_id}' stopped.")
        return 0


class RestartCommand(Command):
    """Restart a server."""

    name = "restart"
    help_text = "restart a server"

    def add_arguments(self, parser) -> None:
        parser.add_argument("server_id")

    def run(self, application, args) -> int:
        application.servers.restart_server(args.server_id)
        print(f"Server '{args.server_id}' restarted.")
        return 0


class StatusCommand(Command):
    """Detailed status of one or all servers."""

    name = "status"
    help_text = "show detailed server status"

    def add_arguments(self, parser) -> None:
        parser.add_argument("server_id", nargs="?", default=None)

    def run(self, application, args) -> int:
        servers = application.servers
        if args.server_id:
            detail = servers.server_detail(args.server_id)
            print(f"Server:     {detail['name']} ({detail['id']})")
            print(f"State:      {detail['state']}")
            print(f"Port:       {detail['port']}")
            print(f"Map:        {detail['map']}")
            print(f"PID:        {detail['pid'] or '-'}")
            print(f"Installed:  {detail['installed']}")
            print(f"Directory:  {detail['install_dir']}")
            return 0
        return ListServersCommand().run(application, args)


class DeleteCommand(Command):
    """Delete a server and its files."""

    name = "delete"
    help_text = "delete a server registration and remove its files"

    def add_arguments(self, parser) -> None:
        parser.add_argument("server_id")
        parser.add_argument("--yes", action="store_true", help="skip confirmation")

    def run(self, application, args) -> int:
        if not args.yes:
            answer = input(f"Delete server '{args.server_id}' and all its files? [y/N] ")
            if answer.strip().lower() not in ("y", "yes"):
                print("Aborted.")
                return 1
        application.servers.delete_server(args.server_id)
        print(f"Server '{args.server_id}' deleted.")
        return 0


class PasswdCommand(Command):
    """Change panel credentials."""

    name = "passwd"
    help_text = "set the panel username and password"

    def add_arguments(self, parser) -> None:
        parser.add_argument("--username", default=None)
        parser.add_argument("--password", required=True)

    def run(self, application, args) -> int:
        username = args.username or application.config.panel.username
        application.config.set_credentials(username, args.password)
        print(f"Credentials updated for user '{username}'.")
        return 0


class ServiceCommand(Command):
    """Manage systemd services for the panel and servers."""

    name = "service"
    help_text = "manage systemd services"

    def add_arguments(self, parser) -> None:
        parser.add_argument("action", choices=["install-panel", "remove-panel", "install-server", "remove-server"])
        parser.add_argument("--server-id", dest="server_id", default=None)
        parser.add_argument("--app-dir", dest="app_dir", default=None, help="directory containing run.py (panel unit)")

    def run(self, application, args) -> int:
        systemd = application.systemd
        if not systemd.available:
            print("systemd is not available on this host.", file=sys.stderr)
            return 1
        if not systemd.is_root:
            print("This command requires root privileges.", file=sys.stderr)
            return 1
        if args.action == "install-panel":
            import pathlib

            app_dir = pathlib.Path(args.app_dir).resolve() if args.app_dir else application.paths.base_dir
            systemd.install_panel_unit(sys.executable, app_dir)
            print(f"Panel service installed and enabled: {constants.PANEL_SERVICE_NAME}")
        elif args.action == "remove-panel":
            systemd.remove_unit(constants.PANEL_SERVICE_NAME)
            print("Panel service removed.")
        elif args.action == "install-server":
            if not args.server_id:
                print("--server-id is required for install-server", file=sys.stderr)
                return 1
            launch = application.servers.launch_preview(args.server_id)
            name = systemd.install_server_unit(args.server_id, " ".join(_shell_quote(launch)))
            print(f"Server service installed: {name}")
        elif args.action == "remove-server":
            if not args.server_id:
                print("--server-id is required for remove-server", file=sys.stderr)
                return 1
            systemd.remove_unit(f"{constants.SERVER_SERVICE_PREFIX}-{args.server_id}")
            print("Server service removed.")
        return 0


def _shell_quote(parts: List[str]) -> List[str]:
    import shlex

    return [shlex.quote(str(part)) for part in parts]


class CommandRegistry:
    """Registry of all CLI commands."""

    def __init__(self) -> None:
        self._commands = {}

    def register(self, command: Command) -> None:
        """Register a command instance by its name."""
        self._commands[command.name] = command

    def get(self, name: str) -> Optional[Command]:
        """Look up a command by name."""
        return self._commands.get(name)

    def all(self) -> dict:
        """All registered commands."""
        return dict(self._commands)


def default_registry() -> CommandRegistry:
    """Build the standard command registry."""
    registry = CommandRegistry()
    for command in (
        ServeCommand(),
        InitCommand(),
        ListServersCommand(),
        InstallCommand(),
        StartCommand(),
        StopCommand(),
        RestartCommand(),
        StatusCommand(),
        DeleteCommand(),
        PasswdCommand(),
        ServiceCommand(),
        VersionCommand(),
    ):
        registry.register(command)
    return registry
