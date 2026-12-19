#!/usr/bin/env python3
"""CSV Manager command line entry point.

Run ``python run.py --help`` to see available commands, or ``python run.py serve``
to start the web management panel on port 9764 (default).
"""

from __future__ import annotations

import sys

from csvm.cli.cli import main

if __name__ == "__main__":
    sys.exit(main())
