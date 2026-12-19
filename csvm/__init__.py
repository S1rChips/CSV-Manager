"""CSV Manager - professional CS2 dedicated server management toolkit.

CSV Manager provides installation, lifecycle, configuration, file and plugin
management for Counter-Strike 2 dedicated servers, exposed through a bilingual
(Persian / English) web panel on port 9764 and a full command line interface.
"""

from __future__ import annotations

from csvm.version import APP_VERSION, VersionInfo

__all__ = ["APP_VERSION", "VersionInfo"]
