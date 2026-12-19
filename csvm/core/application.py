"""Application composition root.

:class:`Application` wires every subsystem together: configuration, logging,
event bus, SteamCMD management, server lifecycle, file management, plugins,
i18n, systemd integration and the web panel. Services are built lazily through
the :class:`ServiceRegistry` so CLI commands only pay for what they use.
"""

from __future__ import annotations

import logging
import threading
from typing import Optional

from csvm import constants
from csvm.core.config import ConfigManager
from csvm.core.environment import EnvironmentChecker
from csvm.core.events import EventBus
from csvm.core.logging_setup import LoggerFactory
from csvm.core.paths import PathResolver
from csvm.core.registry import ServiceRegistry
from csvm.core.security import LoginRateLimiter


class Application:
    """Central facade owning every subsystem of CSV Manager."""

    def __init__(self, base_dir: Optional[str] = None) -> None:
        self.paths = PathResolver(base_dir)
        LoggerFactory.configure(self.paths.log_file)
        self.log: logging.Logger = LoggerFactory.for_module("application")
        self.config = ConfigManager(self.paths.config_file)
        self.bus = EventBus()
        self.registry = ServiceRegistry()
        self.rate_limiter = LoginRateLimiter(
            max_attempts=int(
                self.config.get("advanced.login_max_attempts", constants.LOGIN_MAX_ATTEMPTS)
            ),
            window_seconds=constants.LOGIN_WINDOW_SECONDS,
        )
        self._web_server = None
        self._shutdown_lock = threading.Lock()
        self._register_services()
        self.paths.ensure_directories()
        self.log.info("CSV Manager %s initialised (base: %s)", self.version, self.paths.base_dir)

    # -- static metadata ------------------------------------------------------

    @property
    def version(self) -> str:
        """Application version string."""
        from csvm.version import APP_VERSION

        return APP_VERSION

    # -- service wiring --------------------------------------------------------

    def _register_services(self) -> None:
        registry = self.registry
        registry.set_instance("paths", self.paths)
        registry.set_instance("config", self.config)
        registry.set_instance("bus", self.bus)
        registry.set_instance("rate_limiter", self.rate_limiter)
        registry.register("translator", self._build_translator)
        registry.register("steamcmd", self._build_steamcmd)
        registry.register("installer", self._build_installer)
        registry.register("updater", self._build_updater)
        registry.register("uninstaller", self._build_uninstaller)
        registry.register("validator", self._build_validator)
        registry.register("server_registry", self._build_server_registry)
        registry.register("supervisor", self._build_supervisor)
        registry.register("lifecycle", self._build_lifecycle)
        registry.register("servers", self._build_server_manager)
        registry.register("files", self._build_file_manager)
        registry.register("plugins", self._build_plugin_registry)
        registry.register("plugin_installer", self._build_plugin_installer)
        registry.register("plugin_store", self._build_plugin_store)
        registry.register("systemd", self._build_systemd)
        registry.register("sysinfo", self._build_sysinfo)
        registry.register("web", self._build_web_panel)

    # -- factories --------------------------------------------------------------

    def _build_translator(self):
        from csvm.i18n.translator import LocaleRepository, Translator

        repository = LocaleRepository.load_bundled()
        translator = Translator(repository)
        translator.set_language(self.config.panel.language)
        return translator

    def _build_steamcmd(self):
        from csvm.steam.steamcmd import SteamCMDManager

        return SteamCMDManager(self.paths, self.config)

    def _build_installer(self):
        from csvm.steam.installer import ServerInstaller

        return ServerInstaller(self.steamcmd, self.paths, self.config, self.bus)

    def _build_updater(self):
        from csvm.steam.updater import ServerUpdater

        return ServerUpdater(self.steamcmd, self.config, self.bus)

    def _build_uninstaller(self):
        from csvm.steam.uninstaller import ServerUninstaller

        return ServerUninstaller(self.paths)

    def _build_validator(self):
        from csvm.steam.validator import InstallValidator

        return InstallValidator(self.paths)

    def _build_server_registry(self):
        from csvm.servers.registry import ServerRegistry

        return ServerRegistry(self.paths)

    def _build_supervisor(self):
        from csvm.servers.process import ProcessSupervisor

        return ProcessSupervisor(self.paths, self.bus, self.config)

    def _build_lifecycle(self):
        from csvm.servers.lifecycle import ServerLifecycle

        return ServerLifecycle(self.server_registry, self.supervisor, self.paths, self.bus)

    def _build_server_manager(self):
        from csvm.servers.manager import ServerManager

        return ServerManager(
            self.paths,
            self.config,
            self.bus,
            self.server_registry,
            self.lifecycle,
            self.installer,
            self.updater,
            self.uninstaller,
            self.validator,
        )

    def _build_file_manager(self):
        from csvm.files.manager import FileManager

        return FileManager(self.paths, self.config)

    def _build_plugin_registry(self):
        from csvm.plugins.registry import PluginRegistry

        return PluginRegistry(self.paths, self.bus)

    def _build_plugin_installer(self):
        from csvm.plugins.installer import PluginInstaller

        return PluginInstaller(self.paths, self.plugins, self.bus)

    def _build_plugin_store(self):
        from csvm.plugins.store import PluginStore

        return PluginStore(self.config)

    def _build_systemd(self):
        from csvm.system.systemd import SystemdServiceManager

        return SystemdServiceManager(self.paths, self.config)

    def _build_sysinfo(self):
        from csvm.system.sysinfo import SystemInfoCollector

        return SystemInfoCollector(self.paths.base_dir)

    def _build_web_panel(self):
        from csvm.web.app import WebPanel

        return WebPanel(self)

    # -- convenience accessors ---------------------------------------------------

    @property
    def translator(self):
        """Bilingual translator instance."""
        return self.registry.get("translator")

    @property
    def steamcmd(self):
        """SteamCMD manager instance."""
        return self.registry.get("steamcmd")

    @property
    def installer(self):
        """Server installer instance."""
        return self.registry.get("installer")

    @property
    def updater(self):
        """Server updater instance."""
        return self.registry.get("updater")

    @property
    def uninstaller(self):
        """Server uninstaller instance."""
        return self.registry.get("uninstaller")

    @property
    def validator(self):
        """Install validator instance."""
        return self.registry.get("validator")

    @property
    def server_registry(self):
        """Persistent server registry."""
        return self.registry.get("server_registry")

    @property
    def supervisor(self):
        """Process supervisor instance."""
        return self.registry.get("supervisor")

    @property
    def lifecycle(self):
        """Server lifecycle instance."""
        return self.registry.get("lifecycle")

    @property
    def servers(self):
        """Server manager facade."""
        return self.registry.get("servers")

    @property
    def files(self):
        """File manager facade."""
        return self.registry.get("files")

    @property
    def plugins(self):
        """Plugin registry instance."""
        return self.registry.get("plugins")

    @property
    def plugin_installer(self):
        """Plugin installer instance."""
        return self.registry.get("plugin_installer")

    @property
    def plugin_store(self):
        """Plugin store client instance."""
        return self.registry.get("plugin_store")

    @property
    def systemd(self):
        """systemd integration instance."""
        return self.registry.get("systemd")

    @property
    def sysinfo(self):
        """System info collector instance."""
        return self.registry.get("sysinfo")

    @property
    def web(self):
        """Web panel instance."""
        return self.registry.get("web")

    # -- lifecycle -----------------------------------------------------------------

    def preflight(self, panel_port: Optional[int] = None) -> None:
        """Run environment checks before serving traffic."""
        EnvironmentChecker(str(self.paths.base_dir), panel_port).assert_ready()

    def set_language(self, language: str) -> None:
        """Persist the panel language and update the live translator."""
        self.config.set("panel.language", language)
        self.translator.set_language(language)

    def run_web(self, host: Optional[str] = None, port: Optional[int] = None) -> None:
        """Start the web panel and block until shutdown."""
        panel = self.config.panel
        host = host or panel.host
        port = port or panel.port
        self.preflight(port)
        server = self.web.create_server(host, port)
        self._web_server = server
        self.log.info("Web panel listening on http://%s:%s", host, port)
        try:
            server.serve_forever()
        finally:
            self.log.info("Web panel stopped")

    def shutdown(self) -> None:
        """Stop background processes and the web server gracefully."""
        with self._shutdown_lock:
            try:
                self.supervisor.shutdown_all()
            except Exception:  # pragma: no cover - best effort shutdown
                self.log.exception("Failed to stop managed servers during shutdown")
            if self._web_server is not None:
                try:
                    self._web_server.shutdown()
                except Exception:  # pragma: no cover
                    pass
                self._web_server = None
            self.log.info("Application shutdown complete")
