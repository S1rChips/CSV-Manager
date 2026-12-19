# CSV Manager

Professional, multi-class CS2 (Counter-Strike 2) dedicated server manager written in
Python, with a bilingual (English / Persian) web panel on port **9764**, a modern
yellow theme, a built-in plugin system, a full file manager, and systemd integration
- all without a single emoji in the interface.

مدیریت حرفه‌ای و ماژولار سرور اختصاصی CS2 با زبان پایتون؛ پنل وب دوزبانه (انگلیسی/فارسی)
روی پورت **9764** با تم مدرن زرد، سیستم افزونه داخلی، مدیر فایل کامل و یکپارچگی با systemd.

---

## Features

- **Web management panel** on port `9764` (configurable), modern yellow dark theme,
  no emoji anywhere in the UI.
- **Bilingual interface**: English and Persian (Farsi) with full RTL layout and a
  language switcher; translations cover every page, message and error.
- **Server installation**: register a server, then download the CS2 dedicated files
  (app 730) through SteamCMD with live progress tracking in the panel.
- **Server lifecycle**: start, stop, restart, live console stream (SSE), RCON command
  console, auto restart after crash, update to the latest Steam build.
- **Delete / uninstall servers** including complete removal of files from disk.
- **Download server files**: per-file download plus a one click `tar.gz` archive of
  the whole server directory from the panel.
- **File manager**: browse, create, rename, delete, upload, extract archives, edit
  text configuration files with automatic `.csvm.bak` backups.
- **Plugin system**: install plugins from the built-in store or any URL, enable,
  disable and uninstall them; example plugins included.
- **Complete error handling**: a typed exception hierarchy (40 exception classes),
  every user-facing message translated, nothing raw ever reaches the UI.
- **systemd integration**: create, start, stop, restart and remove systemd units for
  the panel and for each server from the System page.
- **Command line interface**: `serve`, `list`, `install`, `start`, `stop`, `restart`,
  `status`, `delete`, `passwd`, `service`, `init`, `version`.
- **Security**: PBKDF2-SHA256 password hashing, signed sessions, CSRF protection,
  login rate limiting, path traversal guards on every file operation.
- **Modular architecture**: 190+ classes across 11 packages (see
  [ARCHITECTURE.md](ARCHITECTURE.md)).

## Quick install (Linux, one command)

```bash
curl -fsSL https://raw.githubusercontent.com/S1rChips/CSV-manager/main/install.sh -o install.sh && bash install.sh
```

The installer is interactive: it asks for the installation directory, panel port,
language (English / Persian), admin username and password, whether to download
SteamCMD, whether to register the systemd service and whether to open the firewall
port. It works with `curl ... | bash` too, because the prompts read from the
terminal (`/dev/tty`).

Non-interactive mode for automation:

```bash
CSVM_NONINTERACTIVE=1 \
CSVM_INSTALL_DIR=/opt/csvm \
CSVM_PANEL_PORT=9764 \
CSVM_LANGUAGE=en \
CSVM_ADMIN_USER=admin \
CSVM_ADMIN_PASSWORD='change-me-strong' \
CSVM_INSTALL_STEAMCMD=1 \
CSVM_INSTALL_SERVICE=1 \
CSVM_OPEN_FIREWALL=1 \
bash install.sh
```

Supported distributions: Debian/Ubuntu (apt), Fedora/RHEL (dnf/yum), Arch (pacman),
openSUSE (zypper). Requirements: Linux, Python 3.9+, root privileges for install.

Uninstall:

```bash
curl -fsSL https://raw.githubusercontent.com/S1rChips/CSV-manager/main/uninstall.sh | bash
```

## Manual install

```bash
git clone https://github.com/S1rChips/CSV-manager.git
cd CSV-manager
python3 -m venv venv
venv/bin/pip install -r requirements.txt
venv/bin/python run.py init --username admin --password 'your-password' --port 9764 --language en
venv/bin/python run.py serve            # panel on http://0.0.0.0:9764
```

Default data directory: `/opt/csvm` (as root) or `~/.csvm` (as a normal user).
Override with the `CSVM_HOME` environment variable or `--base-dir`.

## CLI usage

```bash
python run.py list                     # list registered servers
python run.py install my-server        # download CS2 files with SteamCMD
python run.py start my-server
python run.py status my-server
python run.py delete my-server
python run.py service install-panel --app-dir .
python run.py version
```

## First CS2 server

1. Sign in to the panel and open **Install**.
2. Choose an identifier (used as the directory name), display name, game port
   (default `27015`), startup map and optional RCON password / GSLT token.
3. Submit; the panel registers the server and immediately starts the SteamCMD
   download with a live progress bar (a full CS2 install is roughly 30 GB).
4. On the server page use **Start** and watch the live console; send commands
   through the RCON box (for example `status`).
5. Edit `game/csgo/cfg/server.cfg` in the file manager or the Config tab; every
   save writes a `.csvm.bak` backup first.

## systemd services

From the System page (or the CLI) you can install units:

- `csvm-panel.service` - runs the web panel and restarts it automatically.
- `csvm-server-<id>.service` - runs one CS2 server under systemd with
  `Restart=on-failure`.

```bash
python run.py service install-panel --app-dir /opt/csvm/app
python run.py service install-server --server-id my-server
systemctl status csvm-panel
```

## Plugins

Open **Plugins** in the panel to browse the store (catalog at
`plugin-store/catalog.json`) or install from any direct URL to a `.py` plugin or
a `.zip` bundle. Plugins receive a context with an event bus, a namespaced logger
and private JSON storage. See [plugin-store/README.md](plugin-store/README.md)
for the full developer guide and the list of events.

## Configuration

All panel configuration lives in `config.json` inside the data directory:

```json
{
  "panel":   { "host": "0.0.0.0", "port": 9764, "username": "admin", "language": "en" },
  "paths":   { "servers_root": "", "steamcmd_dir": "" },
  "features": { "auto_restart_default": false },
  "advanced": { "install_timeout": 7200, "plugin_store_url": "..." }
}
```

Logs are written to `logs/csvm.log` (rotating, 5 MB x 5).

## Security notes

- Change the admin password immediately after installation (Settings page).
- The panel binds to `0.0.0.0`; put it behind a reverse proxy with TLS or restrict
  the port with your firewall for production use.
- File manager operations are strictly jailed inside each server directory; path
  traversal attempts are rejected.

## Project layout

```
csvm/            application package (11 sub-packages, 190+ classes)
  core/          application, config, events, security, paths
  steam/         SteamCMD, installer, updater, uninstaller, validator, ACF parser
  servers/       models, registry, process supervision, lifecycle, console, RCON
  files/         file manager, browser, editor, transfers, archives
  plugins/       plugin base, loader, registry, installer, store
  i18n/          translator + en/fa catalogs
  system/        systemd, sysinfo, ports, dependency checks
  web/           Flask panel: views, auth, templates, static (yellow theme)
  cli/           command line interface
plugin-store/    public plugin catalog + example plugins
install.sh       interactive Linux installer (Q&A)
uninstall.sh     uninstaller
run.py           CLI entry point
```

## License

MIT - see [LICENSE](LICENSE).
