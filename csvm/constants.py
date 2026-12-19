"""Project wide constants for CSV Manager.

All user-facing strings live in the i18n locale catalogs; this module only
contains identifiers, defaults and file system layout names.
"""

from __future__ import annotations

APP_NAME = "CSV Manager"
APP_ID = "csvm"

HOME_ENV_VAR = "CSVM_HOME"

DEFAULT_PANEL_PORT = 9764
DEFAULT_PANEL_HOST = "0.0.0.0"

CS2_APP_ID = 730
CS2_DEFAULT_MAP = "de_dust2"
CS2_DEFAULT_PORT = 27015
CS2_DEFAULT_STARTUP_PLAYERS = 12
CS2_BINARY_RELPATH = "game/bin/linuxsteamrt64/cs2"
CS2_CFG_RELPATH = "game/csgo/cfg"
CS2_SERVER_CFG = "server.cfg"

STEAMCMD_URL = "https://steamcdn-a.akamaihd.net/client/installer/steamcmd_linux.tar.gz"
STEAMCMD_BINARY = "steamcmd"

DEFAULT_MAPS = [
    "de_dust2",
    "de_mirage",
    "de_inferno",
    "de_nuke",
    "de_ancient",
    "de_anubis",
    "de_vertigo",
    "de_overpass",
    "cs_office",
    "cs_agency",
]

SUPPORTED_LANGUAGES = ["en", "fa"]
DEFAULT_LANGUAGE = "en"

DIR_CONFIG_NAME = "config.json"
DIR_SERVERS = "servers"
DIR_PLUGINS = "plugins"
DIR_LOGS = "logs"
DIR_STEAMCMD = "steamcmd"
DIR_DATA = "data"

FILE_SERVERS_REGISTRY = "servers.json"
FILE_PLUGIN_REGISTRY = "plugins.json"

PANEL_SERVICE_NAME = "csvm-panel"
SERVER_SERVICE_PREFIX = "csvm-server"

CONSOLE_BUFFER_SIZE = 4000
CONSOLE_STREAM_HEARTBEAT = 15.0
CONSOLE_STREAM_INTERVAL = 0.4

LOGIN_MAX_ATTEMPTS = 5
LOGIN_WINDOW_SECONDS = 600

UPLOAD_MAX_BYTES = 256 * 1024 * 1024

PLUGIN_STORE_CATALOG_URL = (
    "https://raw.githubusercontent.com/S1rChips/CSV-manager/main/plugin-store/catalog.json"
)

LOG_FILE_NAME = "csvm.log"
LOG_MAX_BYTES = 5 * 1024 * 1024
LOG_BACKUP_COUNT = 5
