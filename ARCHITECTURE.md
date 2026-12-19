# CSV Manager Architecture

The application is a strictly multi-class Python package: every behaviour lives in
a named class inside one of eleven sub-packages. Below is the complete, generated
class inventory of the current release.

## Module map

| Package | Responsibility |
| --- | --- |
| `csvm/core` | Composition root, configuration, events, security, paths, DI registry |
| `csvm/steam` | SteamCMD acquisition, CS2 install/update/uninstall, validation, ACF manifests |
| `csvm/servers` | Server models, registry, process supervision, lifecycle, console, RCON |
| `csvm/files` | File browsing, editing with backups, uploads/downloads, archives |
| `csvm/plugins` | Plugin base classes, loader, registry, installer, remote store |
| `csvm/i18n` | Translator, locale catalogs (English + Persian), formatters |
| `csvm/system` | systemd units and control, host metrics, port checks, dependency checks |
| `csvm/web` | Flask panel: page views, JSON API, auth/CSRF, yellow theme frontend |
| `csvm/cli` | Argument parsing and all CLI commands |
| `csvm/utils` | Process runner, parsers, retry, validation, formatting |
| `csvm/exceptions` | The full typed error hierarchy |

## Runtime flow

1. `Application` resolves the base directory, loads `config.json`, configures logging,
   the event bus and a lazy `ServiceRegistry`.
2. The web panel (`WebPanel`) builds a Flask app with page views and a JSON API;
   every mutating API call requires a CSRF token and an authenticated session.
3. `ServerManager` orchestrates `ServerRegistry` (persistence), `ServerLifecycle`
   (state transitions), `ProcessSupervisor` (child processes and console capture)
   and the Steam modules for installation and updates.
4. `FileManager` jails all panel file operations inside each server directory
   through `PathSafety`.
5. `PluginRegistry` discovers, loads and toggles plugins; `PluginStore` fetches the
   remote catalog for one click installation.
6. `SystemdServiceManager` writes unit files and controls services via `systemctl`.

## Class inventory - 192 classes in total

### `csvm/exceptions.py` - typed exception hierarchy, all derived from ``CSVMError`` with translated ``message_key`` values

- `CSVMError`
- `ConfigurationError`
- `ConfigFileError`
- `ConfigValidationError`
- `ValidationError`
- `ServerError`
- `ServerNotFoundError`
- `ServerAlreadyExistsError`
- `ServerRunningError`
- `ServerNotRunningError`
- `ServerStateError`
- `InstallationError`
- `SteamCMDError`
- `SteamCMDNotFoundError`
- `UpdateError`
- `UninstallError`
- `DownloadError`
- `ArchiveError`
- `FileAccessError`
- `PathTraversalError`
- `PluginError`
- `PluginNotFoundError`
- `PluginInstallError`
- `PluginLoadError`
- `PluginAPIError`
- `WebPanelError`
- `AuthenticationError`
- `AuthorizationError`
- `SessionError`
- `SystemdError`
- `PortInUseError`
- `NetworkError`
- `RCONError`
- `RCONConnectionError`
- `RCONAuthError`
- `DependencyError`
- `EnvironmentCheckError`
- `I18nError`
- `CommandExecutionError`

### `csvm/version.py` - version metadata

- `VersionInfo`

### `csvm/utils/` - shared utilities

- `TimestampFormatter`
- `UptimeFormatter`
- `ProgressSample`
- `SteamProgressParser`
- `OutputParser`
- `KeyValueParser`
- `TimeoutPolicy`
- `CommandResult`
- `CommandRunner`
- `BackoffStrategy`
- `RetryPolicy`
- `Validator`
- `InputSanitizer`

### `csvm/core/` - application framework

- `Application`
- `ConfigSchema`
- `PanelConfig`
- `ConfigManager`
- `SystemDependency`
- `EnvironmentChecker`
- `EventNames`
- `Event`
- `EventBus`
- `LoggerFactory`
- `PathResolver`
- `ServiceRegistry`
- `PasswordHasher`
- `TokenGenerator`
- `LoginRateLimiter`

### `csvm/steam/` - SteamCMD integration

- `InstallStage`
- `InstallProgress`
- `InstallJobTracker`
- `ServerInstaller`
- `AcfManifest`
- `AppManifestParser`
- `SteamDownloadSession`
- `SteamCMDManager`
- `RemovalTarget`
- `ServerUninstaller`
- `UpdateReporter`
- `ServerUpdater`
- `InstallCheckResult`
- `InstallValidator`

### `csvm/servers/` - server domain

- `ConsoleLine`
- `ConsoleBuffer`
- `ServerLifecycle`
- `ServerManager`
- `ServerState`
- `ServerDefaults`
- `ServerConfig`
- `LaunchOptions`
- `ServerSummary`
- `Server`
- `OutputReader`
- `ProcessEntry`
- `ServerProcess`
- `RestartWatcher`
- `ProcessSupervisor`
- `RCONPacketType`
- `RCONPacket`
- `RCONClient`
- `ServerRegistry`

### `csvm/files/` - file management

- `ArchiveHandler`
- `ArchiveStore`
- `FileEntry`
- `FileBrowser`
- `BackupManager`
- `ConfigEditor`
- `FileManager`
- `PathSafety`
- `FileUploader`
- `FileDownloader`

### `csvm/plugins/` - plugin subsystem

- `PluginAPI`
- `PluginContext`
- `Plugin`
- `DownloadedPlugin`
- `PluginDownloader`
- `PluginInstaller`
- `LoadedPlugin`
- `PluginLoader`
- `PluginMetadata`
- `PluginStoreEntry`
- `PluginRegistry`
- `CatalogResponse`
- `PluginStore`

### `csvm/i18n/` - internationalisation

- `Language`
- `LocaleRepository`
- `Translator`
- `LocaleFormatter`

### `csvm/system/` - system integration

- `DependencyStatus`
- `DependencyChecker`
- `PortChecker`
- `SystemSnapshot`
- `SystemInfoCollector`
- `UnitFileWriter`
- `SystemdServiceManager`

### `csvm/web/` - web panel

- `PanelBundle`
- `WebPanel`
- `LoginOutcome`
- `CsrfTokenManager`
- `WebAuthenticator`
- `SessionManager`
- `TemplateContext`
- `ApiResponseBuilder`
- `AuthApiView`
- `SessionApiView`
- `LocaleApiView`
- `FilesApiView`
- `FileOpsApiView`
- `FileContentApiView`
- `FileDownloadApiView`
- `FileUploadApiView`
- `ServerArchiveApiView`
- `PluginsApiView`
- `PluginStoreApiView`
- `PluginInstallApiView`
- `PluginToggleApiView`
- `PluginDeleteApiView`
- `ServersApiView`
- `ServerDetailApiView`
- `ServerConfigApiView`
- `ServerActionsApiView`
- `InstallApiView`
- `ConsoleApiView`
- `ConsoleStreamView`
- `SettingsApiView`
- `CredentialsApiView`
- `SystemApiView`
- `ServiceApiView`
- `DashboardView`
- `LoginView`
- `LogoutView`
- `InstallPageView`
- `ServerDetailPage`
- `FilesPageView`
- `PluginsPageView`
- `SettingsPageView`
- `SystemPageView`

### `csvm/cli/` - command line interface

- `CommandLineInterface`
- `Command`
- `VersionCommand`
- `ServeCommand`
- `InitCommand`
- `ListServersCommand`
- `InstallCommand`
- `StartCommand`
- `StopCommand`
- `RestartCommand`
- `StatusCommand`
- `DeleteCommand`
- `PasswdCommand`
- `ServiceCommand`
- `CommandRegistry`

## API surface

Pages: `/` (dashboard), `/login`, `/install`, `/servers/<id>`, `/files`, `/plugins`, `/settings`, `/system`.

JSON API (all mutations require the `X-CSRF-Token` header):

- `POST /api/login, GET /api/session, GET|POST /api/i18n`
- `GET|POST /api/servers, GET|DELETE /api/servers/<id>, GET|PUT /api/servers/<id>/config`
- `POST /api/servers/<id>/actions (start|stop|restart|update)`
- `POST /api/servers/<id>/install, GET /api/install/jobs`
- `GET|POST /api/servers/<id>/console, GET /api/servers/<id>/console/stream (SSE)`
- `GET /api/servers/<id>/files, POST /api/servers/<id>/files/ops (mkdir|delete|rename|backup|extract)`
- `GET|PUT /api/servers/<id>/file/content, GET /api/servers/<id>/file/download, POST /api/servers/<id>/file/upload`
- `GET /api/servers/<id>/archive (tar.gz of the whole server)`
- `GET /api/plugins, GET /api/plugins/store, POST /api/plugins/install, POST|DELETE /api/plugins/<name>`
- `GET /api/system/info, POST /api/system/service (panel and per server units)`
- `GET|PUT /api/settings, POST /api/settings/credentials`
