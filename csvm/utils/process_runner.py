"""Process execution helpers with robust error handling.

:class:`CommandRunner` wraps :mod:`subprocess` and guarantees that every
execution returns a :class:`CommandResult` or raises a typed
``CommandExecutionError``; it never leaks raw processes and always captures
combined output for logs and diagnostics.
"""

from __future__ import annotations

import logging
import subprocess
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from csvm.exceptions import CommandExecutionError

StreamCallback = Callable[[str], None]


@dataclass
class TimeoutPolicy:
    """Encapsulates timeout behaviour for external commands."""

    soft_seconds: int = 600
    hard_seconds: int = 7200

    def clamp(self, requested: Optional[int]) -> int:
        """Return a timeout bounded by the configured policy."""
        if requested is None:
            return self.hard_seconds
        return max(1, min(int(requested), self.hard_seconds))


@dataclass
class CommandResult:
    """Immutable result of an external command execution."""

    command: List[str]
    exit_code: int
    stdout: str
    stderr: str
    duration: float = 0.0

    @property
    def ok(self) -> bool:
        """Whether the command exited successfully."""
        return self.exit_code == 0

    @property
    def combined_tail(self) -> str:
        """A compact tail of combined output used for error reporting."""
        text = (self.stderr or "") + "\n" + (self.stdout or "")
        lines = [ln for ln in text.splitlines() if ln.strip()]
        return "\n".join(lines[-12:])


class CommandRunner:
    """Runs external programs with logging, timeouts and streaming."""

    def __init__(self, logger: Optional[logging.Logger] = None, timeout_policy: Optional[TimeoutPolicy] = None) -> None:
        self._log = logger or logging.getLogger(__name__)
        self._policy = timeout_policy or TimeoutPolicy()

    def run(
        self,
        command: List[str],
        *,
        cwd: Optional[str] = None,
        env: Optional[Dict[str, str]] = None,
        timeout: Optional[int] = None,
        check: bool = False,
        stream_callback: Optional[StreamCallback] = None,
        error_message: str = "Command failed",
    ) -> CommandResult:
        """Execute ``command`` and return a :class:`CommandResult`.

        When ``stream_callback`` is provided, decoded output lines are forwarded
        while the process runs so progress can be surfaced live.
        """
        import time

        effective_timeout = self._policy.clamp(timeout)
        self._log.debug("Executing: %s (cwd=%s)", " ".join(command), cwd)
        started = time.monotonic()
        try:
            process = subprocess.Popen(
                command,
                cwd=cwd,
                env=env,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT if stream_callback else subprocess.PIPE,
                stdin=subprocess.DEVNULL,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
        except FileNotFoundError as exc:
            raise CommandExecutionError(error_message, detail=str(exc)) from exc
        except PermissionError as exc:
            raise CommandExecutionError(error_message, detail=str(exc)) from exc

        stdout_chunks: List[str] = []
        stderr_chunks: List[str] = []

        def drain(stream, sink: List[str]) -> None:
            if stream is None:
                return
            try:
                for line in iter(stream.readline, ""):
                    sink.append(line)
                    if stream_callback is not None:
                        stream_callback(line.rstrip("\n"))
            finally:
                try:
                    stream.close()
                except Exception:  # pragma: no cover - defensive close
                    pass

        import threading

        threads = [
            threading.Thread(target=drain, args=(process.stdout, stdout_chunks), daemon=True),
        ]
        if not stream_callback:
            threads.append(threading.Thread(target=drain, args=(process.stderr, stderr_chunks), daemon=True))
        for thread in threads:
            thread.start()

        try:
            exit_code = process.wait(timeout=effective_timeout)
        except subprocess.TimeoutExpired as exc:
            process.kill()
            process.wait(timeout=10)
            raise CommandExecutionError(
                error_message,
                detail=f"Timed out after {effective_timeout}s",
            ) from exc

        for thread in threads:
            thread.join(timeout=5)
        duration = time.monotonic() - started

        result = CommandResult(
            command=list(command),
            exit_code=exit_code,
            stdout="".join(stdout_chunks),
            stderr="".join(stderr_chunks),
            duration=duration,
        )
        self._log.debug(
            "Command finished in %.1fs with code %s", duration, exit_code
        )
        if check and not result.ok:
            raise CommandExecutionError(error_message, detail=result.combined_tail)
        return result

    def run_simple(self, command: List[str], **kwargs) -> CommandResult:
        """Shortcut for :meth:`run` with streaming disabled."""
        kwargs.pop("stream_callback", None)
        return self.run(command, **kwargs)
