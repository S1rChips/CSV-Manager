"""System command dependency checks."""

from __future__ import annotations

import shutil
from dataclasses import dataclass
from typing import List


@dataclass
class DependencyStatus:
    """Result of checking one external command."""

    command: str
    path: str = ""
    found: bool = False

    def to_dict(self) -> dict:
        """Serialise for API responses."""
        return {"command": self.command, "path": self.path, "found": self.found}


class DependencyChecker:
    """Verifies external tools CSV Manager relies on."""

    REQUIRED = ["python3", "tar"]
    OPTIONAL = ["curl", "steamcmd", "systemctl"]

    def check(self, name: str) -> DependencyStatus:
        """Check a single command."""
        path = shutil.which(name)
        return DependencyStatus(command=name, path=path or "", found=bool(path))

    def check_all(self) -> List[DependencyStatus]:
        """Check required and optional commands."""
        results = []
        for name in self.REQUIRED + self.OPTIONAL:
            results.append(self.check(name))
        return results

    def missing_required(self) -> List[str]:
        """Names of required commands that are not installed."""
        return [d.command for d in self.check_all() if d.command in self.REQUIRED and not d.found]
