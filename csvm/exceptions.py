"""Complete exception hierarchy for CSV Manager.

Every error raised by the application derives from :class:`CSVMError`. Each
class carries a ``message_key`` that resolves to a translated, user facing
message through the i18n layer, so no user interface ever shows raw tracebacks.
"""

from __future__ import annotations

from typing import Optional


class CSVMError(Exception):
    """Base class for every error raised by CSV Manager."""

    message_key = "errors.internal"
    default_message = "An internal error occurred."

    def __init__(
        self,
        message: Optional[str] = None,
        *,
        detail: Optional[str] = None,
        message_key: Optional[str] = None,
    ) -> None:
        self.detail = detail
        if message_key:
            self.message_key = message_key
        self.message = message or self.default_message
        super().__init__(self.message)

    def __str__(self) -> str:
        if self.detail:
            return f"{self.message}: {self.detail}"
        return self.message


# ---------------------------------------------------------------------------
# Configuration and validation
# ---------------------------------------------------------------------------


class ConfigurationError(CSVMError):
    """Base class for configuration related failures."""

    message_key = "errors.configuration"
    default_message = "Configuration error."


class ConfigFileError(ConfigurationError):
    """Raised when the configuration file cannot be read or written."""

    message_key = "errors.config_file"
    default_message = "The configuration file could not be accessed."


class ConfigValidationError(ConfigurationError):
    """Raised when configuration values fail schema validation."""

    message_key = "errors.config_validation"
    default_message = "Configuration values are invalid."


class ValidationError(CSVMError):
    """Raised when user supplied input fails validation rules."""

    message_key = "errors.validation"
    default_message = "The provided input is invalid."


# ---------------------------------------------------------------------------
# Server management
# ---------------------------------------------------------------------------


class ServerError(CSVMError):
    """Base class for server management failures."""

    message_key = "errors.server"
    default_message = "A server operation failed."


class ServerNotFoundError(ServerError):
    """Raised when a server id is not present in the registry."""

    message_key = "errors.server_not_found"
    default_message = "The requested server does not exist."


class ServerAlreadyExistsError(ServerError):
    """Raised when creating a server whose id already exists."""

    message_key = "errors.server_exists"
    default_message = "A server with this identifier already exists."


class ServerRunningError(ServerError):
    """Raised when an operation requires the server to be stopped."""

    message_key = "errors.server_running"
    default_message = "The server is running; stop it first."


class ServerNotRunningError(ServerError):
    """Raised when an operation requires the server to be running."""

    message_key = "errors.server_not_running"
    default_message = "The server is not running."


class ServerStateError(ServerError):
    """Raised when an action conflicts with the current server state."""

    message_key = "errors.server_state"
    default_message = "The action is not allowed in the current state."


# ---------------------------------------------------------------------------
# Installation and SteamCMD
# ---------------------------------------------------------------------------


class InstallationError(CSVMError):
    """Raised when a server installation fails."""

    message_key = "errors.installation"
    default_message = "The server installation failed."


class SteamCMDError(CSVMError):
    """Raised when SteamCMD reports a failure."""

    message_key = "errors.steamcmd"
    default_message = "SteamCMD reported a failure."


class SteamCMDNotFoundError(SteamCMDError):
    """Raised when the SteamCMD binary is missing."""

    message_key = "errors.steamcmd_missing"
    default_message = "SteamCMD was not found on this system."


class UpdateError(CSVMError):
    """Raised when a server update fails."""

    message_key = "errors.update"
    default_message = "The server update failed."


class UninstallError(CSVMError):
    """Raised when removing a server installation fails."""

    message_key = "errors.uninstall"
    default_message = "The server could not be removed."


class DownloadError(CSVMError):
    """Raised when downloading remote content fails."""

    message_key = "errors.download"
    default_message = "A download operation failed."


class ArchiveError(CSVMError):
    """Raised when creating or extracting archives fails."""

    message_key = "errors.archive"
    default_message = "The archive operation failed."


# ---------------------------------------------------------------------------
# File operations
# ---------------------------------------------------------------------------


class FileAccessError(CSVMError):
    """Raised when a file operation fails on the file system."""

    message_key = "errors.file_access"
    default_message = "The file operation failed."


class PathTraversalError(FileAccessError):
    """Raised when a path escapes the allowed root directory."""

    message_key = "errors.path_traversal"
    default_message = "Access outside the allowed directory is not permitted."


# ---------------------------------------------------------------------------
# Plugins
# ---------------------------------------------------------------------------


class PluginError(CSVMError):
    """Base class for plugin subsystem failures."""

    message_key = "errors.plugin"
    default_message = "A plugin operation failed."


class PluginNotFoundError(PluginError):
    """Raised when a plugin name is unknown."""

    message_key = "errors.plugin_not_found"
    default_message = "The requested plugin does not exist."


class PluginInstallError(PluginError):
    """Raised when installing or uninstalling a plugin fails."""

    message_key = "errors.plugin_install"
    default_message = "The plugin installation failed."


class PluginLoadError(PluginError):
    """Raised when a plugin module cannot be imported or initialised."""

    message_key = "errors.plugin_load"
    default_message = "The plugin could not be loaded."


class PluginAPIError(PluginError):
    """Raised when a plugin misuses the plugin API."""

    message_key = "errors.plugin_api"
    default_message = "The plugin API call failed."


# ---------------------------------------------------------------------------
# Web panel, authentication and sessions
# ---------------------------------------------------------------------------


class WebPanelError(CSVMError):
    """Raised when the web panel fails to start or operate."""

    message_key = "errors.web_panel"
    default_message = "The web panel reported a failure."


class AuthenticationError(CSVMError):
    """Raised when login credentials are wrong."""

    message_key = "errors.authentication"
    default_message = "Invalid username or password."


class AuthorizationError(CSVMError):
    """Raised when an authenticated session lacks permission."""

    message_key = "errors.authorization"
    default_message = "You do not have permission to perform this action."


class SessionError(CSVMError):
    """Raised when a session is missing or expired."""

    message_key = "errors.session"
    default_message = "Your session has expired; please sign in again."


# ---------------------------------------------------------------------------
# System services, network and environment
# ---------------------------------------------------------------------------


class SystemdError(CSVMError):
    """Raised when a systemd operation fails."""

    message_key = "errors.systemd"
    default_message = "The systemd operation failed."


class PortInUseError(CSVMError):
    """Raised when a required network port is already occupied."""

    message_key = "errors.port_in_use"
    default_message = "The required port is already in use."


class NetworkError(CSVMError):
    """Raised when a network operation fails."""

    message_key = "errors.network"
    default_message = "A network operation failed."


class RCONError(CSVMError):
    """Base class for RCON protocol failures."""

    message_key = "errors.rcon"
    default_message = "The RCON operation failed."


class RCONConnectionError(RCONError):
    """Raised when the RCON socket cannot be established."""

    message_key = "errors.rcon_connection"
    default_message = "The RCON connection could not be established."


class RCONAuthError(RCONError):
    """Raised when RCON authentication is rejected."""

    message_key = "errors.rcon_auth"
    default_message = "RCON authentication failed."


class DependencyError(CSVMError):
    """Raised when a required system dependency is missing."""

    message_key = "errors.dependency"
    default_message = "A required system dependency is missing."


class EnvironmentCheckError(CSVMError):
    """Raised when the runtime environment fails preflight checks."""

    message_key = "errors.environment"
    default_message = "The environment does not meet the requirements."


class I18nError(CSVMError):
    """Raised when translation catalog operations fail."""

    message_key = "errors.i18n"
    default_message = "The translation layer reported a failure."


class CommandExecutionError(CSVMError):
    """Raised when an external command cannot be executed."""

    message_key = "errors.command"
    default_message = "An external command could not be executed."
