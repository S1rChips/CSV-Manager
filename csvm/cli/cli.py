"""Argument parsing and dispatch for the CSV Manager CLI."""

from __future__ import annotations

import argparse
import sys

from csvm import constants
from csvm.cli.commands import default_registry
from csvm.exceptions import CSVMError


class CommandLineInterface:
    """Parses arguments, builds the application and dispatches commands."""

    def __init__(self) -> None:
        self._registry = default_registry()

    def build_parser(self) -> argparse.ArgumentParser:
        """Create the top level argument parser with subcommands."""
        parser = argparse.ArgumentParser(
            prog="csvm",
            description=f"{constants.APP_NAME} - professional CS2 dedicated server manager",
        )
        parser.add_argument("--base-dir", default=None, help="override the application base directory")
        parser.add_argument("--language", default=None, choices=constants.SUPPORTED_LANGUAGES, help="interface language")
        subparsers = parser.add_subparsers(dest="command", metavar="<command>")
        for name, command in self._registry.all().items():
            sub = subparsers.add_parser(name, help=command.help_text)
            command.add_arguments(sub)
        return parser

    def main(self, argv=None) -> int:
        """Entry point returning the process exit code."""
        parser = self.build_parser()
        args = parser.parse_args(argv)
        if not args.command:
            parser.print_help()
            return 0
        try:
            from csvm.core.application import Application

            application = Application(base_dir=args.base_dir)
            if args.language:
                application.set_language(args.language)
            command = self._registry.get(args.command)
            assert command is not None
            return command.run(application, args)
        except CSVMError as error:
            print(f"Error: {error}", file=sys.stderr)
            return 1
        except KeyboardInterrupt:
            print("\nInterrupted.", file=sys.stderr)
            return 130


def main(argv=None) -> int:
    """Module level entry point used by ``run.py`` and the console script."""
    return CommandLineInterface().main(argv)
