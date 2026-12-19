#!/usr/bin/env bash
# =============================================================================
# CSV Manager - one command installer for Linux
#
#   curl -fsSL https://raw.githubusercontent.com/S1rChips/CSV-manager/main/install.sh -o install.sh && bash install.sh
#   (or) curl -fsSL https://raw.githubusercontent.com/S1rChips/CSV-manager/main/install.sh | bash
#
# Interactive question and answer setup. Non-interactive mode:
#   CSVM_NONINTERACTIVE=1 \
#   CSVM_INSTALL_DIR=/opt/csvm CSVM_PANEL_PORT=9764 CSVM_LANGUAGE=en \
#   CSVM_ADMIN_USER=admin CSVM_ADMIN_PASSWORD='strong-pass' \
#   CSVM_INSTALL_STEAMCMD=1 CSVM_INSTALL_SERVICE=1 CSVM_OPEN_FIREWALL=0 \
#   bash install.sh
# =============================================================================
set -euo pipefail

REPO_OWNER="S1rChips"
REPO_NAME="CSV-manager"
BRANCH="main"
TARBALL_URL="https://codeload.github.com/${REPO_OWNER}/${REPO_NAME}/tar.gz/refs/heads/${BRANCH}"
STEAMCMD_URL="https://steamcdn-a.akamaihd.net/client/installer/steamcmd_linux.tar.gz"

YELLOW='\033[0;33m'; GREEN='\033[0;32m'; RED='\033[0;31m'; CYAN='\033[0;36m'; NC='\033[0m'
info() { echo -e "${YELLOW}[CSV]${NC} $*"; }
ok()   { echo -e "${GREEN}[ OK ]${NC} $*"; }
err()  { echo -e "${RED}[FAIL]${NC} $*" >&2; }
hdr()  { echo -e "\n${CYAN}== $* ==${NC}"; }

# ---------------------------------------------------------------------------
# Interactive prompts read from /dev/tty so "curl | bash" stays interactive.
# In non-interactive mode the value comes from the environment or the default.
# ---------------------------------------------------------------------------
ask() { # ask <var> <prompt> <default>
  local __var="$1" __prompt="$2" __default="${3-}" __answer=""
  if [ "${CSVM_NONINTERACTIVE:-0}" = "1" ]; then
    __answer="${!__var:-$__default}"
  else
    if read -r -p "$__prompt [$__default]: " __answer < /dev/tty 2>/dev/null; then
      :
    else
      __answer=""
    fi
    __answer="${__answer:-$__default}"
  fi
  printf -v "$__var" '%s' "$__answer"
}

ask_yesno() { # ask_yesno <var> <prompt> <y|n default>
  local __var="$1" __prompt="$2" __default="$3" __answer=""
  ask "$__var" "$__prompt (y/n)" "$__default"
  case "${!__var,,}" in
    y|yes) printf -v "$__var" 'y' ;;
    *)     printf -v "$__var" 'n' ;;
  esac
}

gen_password() {
  python3 - <<'PY'
import secrets, string
alphabet = string.ascii_letters + string.digits
print("".join(secrets.choice(alphabet) for _ in range(16)))
PY
}

require_root() {
  if [ "$(id -u)" -ne 0 ]; then
    err "This installer must run as root (sudo)."
    exit 1
  fi
}

detect_package_manager() {
  if command -v apt-get >/dev/null 2>&1; then echo "apt";
  elif command -v dnf >/dev/null 2>&1; then echo "dnf";
  elif command -v yum >/dev/null 2>&1; then echo "yum";
  elif command -v pacman >/dev/null 2>&1; then echo "pacman";
  elif command -v zypper >/dev/null 2>&1; then echo "zypper";
  else echo "unknown"; fi
}

install_system_deps() {
  local pm="$1"
  info "Installing system dependencies with $pm ..."
  case "$pm" in
    apt)
      export DEBIAN_FRONTEND=noninteractive
      apt-get update -y
      apt-get install -y python3 python3-venv python3-pip curl tar ca-certificates lib32gcc-s1 || true
      ;;
    dnf|yum)
      $pm install -y python3 python3-pip curl tar ca-certificates glibc.i686 libgcc.i686 || true
      ;;
    pacman)
      pacman -Sy --noconfirm python python-pip curl tar lib32-gcc-libs || true
      ;;
    zypper)
      zypper --non-interactive install python3 python3-pip curl tar || true
      ;;
    *)
      err "Unknown package manager; install python3, curl and tar manually."
      return 1
      ;;
  esac
  ok "System dependencies ready"
}

install_steamcmd() {
  local target_dir="$1"
  info "Downloading SteamCMD to $target_dir ..."
  mkdir -p "$target_dir"
  curl -fsSL "$STEAMCMD_URL" -o /tmp/csvm-steamcmd.tar.gz
  tar -xzf /tmp/csvm-steamcmd.tar.gz -C "$target_dir"
  rm -f /tmp/csvm-steamcmd.tar.gz
  chmod +x "$target_dir/steamcmd" 2>/dev/null || true
  ok "SteamCMD installed at $target_dir/steamcmd"
}

open_firewall_port() {
  local port="$1"
  if command -v ufw >/dev/null 2>&1; then
    ufw allow "$port"/tcp >/dev/null 2>&1 && ok "ufw: allowed port $port" || info "ufw rule skipped"
  elif command -v firewall-cmd >/dev/null 2>&1; then
    firewall-cmd --permanent --add-port="${port}/tcp" >/dev/null 2>&1 \
      && firewall-cmd --reload >/dev/null 2>&1 \
      && ok "firewalld: allowed port $port" || info "firewalld rule skipped"
  else
    info "No ufw/firewalld detected; open port $port/tcp in your cloud firewall manually."
  fi
}

main() {
  echo -e "${YELLOW}"
  cat <<'BANNER'
  ____ ____    __  __
 / ___|  _ \  |  \/  | __ _ _ __   __ _  ___ _ __
| |   | |_) | | |\/| |/ _` | '_ \ / _` |/ _ \ '__|
| |___|  _ <  | |  | | (_| | | | | (_| |  __/ |
 \____|_| \_\ |_|  |_|\__,_|_| |_|\__, |\___|_|
                                  |___/
      CS2 Dedicated Server Manager - installer
BANNER
  echo -e "${NC}"

  require_root
  local pm
  pm=$(detect_package_manager)

  # ------------------------------------------------------------------ questions
  hdr "Setup questions"
  ask install_dir "Installation directory" "/opt/csvm"
  ask panel_port "Web panel port" "9764"
  ask language "Panel language (en / fa)" "en"
  ask admin_user "Panel admin username" "admin"
  local generated
  generated=$(gen_password)
  ask admin_pass "Panel admin password" "$generated"
  ask_yesno want_deps "Install system packages (python3, curl, tar)" "y"
  ask_yesno want_steamcmd "Download SteamCMD now" "y"
  ask_yesno want_service "Install and start the systemd panel service" "y"
  ask_yesno want_firewall "Open the panel port in ufw/firewalld" "n"

  hdr "Summary"
  info "Install directory : $install_dir"
  info "Panel port        : $panel_port"
  info "Language          : $language"
  info "Admin user        : $admin_user"
  info "systemd service   : $want_service"
  echo ""

  # ------------------------------------------------------------------ dependencies
  if [ "$want_deps" = "y" ]; then
    install_system_deps "$pm"
  fi
  command -v python3 >/dev/null 2>&1 || { err "python3 is required but missing."; exit 1; }

  # ------------------------------------------------------------------ download application
  hdr "Downloading CSV Manager ($BRANCH branch)"
  mkdir -p "$install_dir"
  local tmp_tar
  tmp_tar=$(mktemp -u /tmp/csvm-app-XXXX.tar.gz)
  curl -fsSL "$TARBALL_URL" -o "$tmp_tar"
  rm -rf "$install_dir/app"
  mkdir -p "$install_dir/app"
  tar -xzf "$tmp_tar" -C "$install_dir/app" --strip-components=1
  rm -f "$tmp_tar"
  ok "Application code at $install_dir/app"

  # ------------------------------------------------------------------ python environment
  hdr "Preparing Python environment"
  python3 -m venv "$install_dir/venv"
  "$install_dir/venv/bin/pip" install --quiet --upgrade pip
  "$install_dir/venv/bin/pip" install --quiet -r "$install_dir/app/requirements.txt"
  ok "Virtual environment ready"

  # ------------------------------------------------------------------ steamcmd
  if [ "$want_steamcmd" = "y" ]; then
    install_steamcmd "$install_dir/steamcmd"
  fi

  # ------------------------------------------------------------------ configuration
  hdr "Writing configuration"
  export CSVM_HOME="$install_dir/data"
  mkdir -p "$CSVM_HOME"
  "$install_dir/venv/bin/python" "$install_dir/app/run.py" init \
    --username "$admin_user" \
    --password "$admin_pass" \
    --port "$panel_port" \
    --language "$language"
  ok "Configuration written to $CSVM_HOME/config.json"

  # ------------------------------------------------------------------ systemd service
  if [ "$want_service" = "y" ]; then
    hdr "Installing systemd service"
    "$install_dir/venv/bin/python" "$install_dir/app/run.py" service install-panel \
      --app-dir "$install_dir/app"
    systemctl start csvm-panel.service || true
    ok "Panel service installed and started (csvm-panel)"
  fi

  # ------------------------------------------------------------------ firewall
  if [ "$want_firewall" = "y" ]; then
    open_firewall_port "$panel_port"
  fi

  # ------------------------------------------------------------------ done
  hdr "Installation complete"
  local ip
  ip=$(hostname -I 2>/dev/null | awk '{print $1}')
  ip="${ip:-127.0.0.1}"
  echo ""
  ok "CSV Manager is installed."
  info "Web panel   : http://${ip}:${panel_port}"
  info "Login       : $admin_user"
  info "Password    : $admin_pass   (change it in Settings after first login)"
  info "Data dir    : $CSVM_HOME"
  info "Logs        : $CSVM_HOME/logs/csvm.log"
  if [ "$want_service" = "y" ]; then
    info "Service     : systemctl status csvm-panel"
  else
    info "Start manual: CSVM_HOME=$install_dir/data $install_dir/venv/bin/python $install_dir/app/run.py serve --port $panel_port"
  fi
  echo ""
  info "Next: sign in, open the Install page and create your first CS2 server."
  echo ""
}

main "$@"
