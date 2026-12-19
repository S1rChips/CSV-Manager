# Changelog

All notable changes of CSV Manager are documented here.

## 1.0.0 - 2026-12-19

### Added

- Multi-class Python application: 190+ classes across 11 packages.
- Web management panel on port 9764 with a modern yellow dark theme and no emoji.
- Bilingual interface: English and Persian with full RTL layout.
- CS2 server installation through SteamCMD with live progress tracking.
- Server lifecycle: start, stop, restart, live console (SSE), RCON console,
  auto restart after crash, updates to the latest Steam build.
- Server deletion including complete file removal.
- File downloads: single file plus whole server tar.gz archive.
- File manager: browse, create, rename, delete, upload, extract archives and
  edit configuration files with automatic backups.
- Plugin system with remote store catalog, URL installation, enable/disable
  and two example plugins.
- systemd integration for the panel and per server units.
- Command line interface with 12 commands.
- Interactive Linux installer (install.sh) and uninstaller (uninstall.sh).
- Security: PBKDF2 password hashing, signed sessions, CSRF protection,
  login rate limiting, path traversal guards.
