"""Allow ``python -m csvm`` execution."""

from __future__ import annotations

import sys

from csvm.cli.cli import main

if __name__ == "__main__":
    sys.exit(main())
