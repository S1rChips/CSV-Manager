#!/usr/bin/env bash
# =============================================================================
# CSV Manager uninstaller
# Stops and removes the systemd services and optionally deletes all files.
# =============================================================================
set -euo pipefail

YELLOW='\033[0;33m'; GREEN='\033[0;32m'; RED='\033[0;31m'; CYAN='\033[0;36m'; NC='\033[0m'
info() { echo -e "${YELLOW}[CSV]${NC} $*"; }
ok()   { echo -e "${GREEN}[ OK ]${NC} $*"; }
err()  { echo -e "${RED}[FAIL]${NC} $*" >&2; }

ask() { # ask <var> <prompt> <default>
  local __var="$1" __prompt="$2" __default="${3-}" __answer=""
  if [ "${CSVM_NONINTERACTIVE:-0}" = "1" ]; then
    __answer="${!__var:-$__default}"
  else
    if read -r -p "$__prompt [$__default]: " __answer < /dev/tty 2>/dev/null; then :; else __answer=""; fi
    __answer="${__answer:-$__default}"
  fi
  printf -v "$__var" '%s' "$__answer"
}

ask_yesno() {
  local __var="$1" __prompt="$2" __default="$3"
  ask "$__var" "$__prompt (y/n)" "$__default"
  case "${!__var,,}" in
    y|yes) printf -v "$__var" 'y' ;;
    *)     printf -v "$__var" 'n' ;;
  esac
}

main() {
  echo -e "${CYAN}CSV Manager uninstaller${NC}\n"

  if [ "$(id -u)" -ne 0 ]; then
    err "Run as root (sudo)."
    exit 1
  fi

  ask install_dir "Installation directory to remove" "/opt/csvm"
  ask_yesno remove_data "Delete all data (servers, plugins, config, logs)" "n"

  # ------------------------------------------------------------------ services
  info "Removing systemd services ..."
  if command -v systemctl >/dev/null 2>&1; then
    systemctl stop csvm-panel.service 2>/dev/null || true
    systemctl disable csvm-panel.service 2>/dev/null || true
    rm -f /etc/systemd/system/csvm-panel.service
    for unit in /etc/systemd/system/csvm-server-*.service; do
      if [ -e "$unit" ]; then
        systemctl stop "$(basename "$unit")" 2>/dev/null || true
        systemctl disable "$(basename "$unit")" 2>/dev/null || true
        rm -f "$unit"
      fi
    done
    systemctl daemon-reload 2>/dev/null || true
  fi
  ok "Services removed"

  # ------------------------------------------------------------------ processes
  pkill -f "run.py serve" 2>/dev/null || true
  pkill -f "cs2 -dedicated" 2>/dev/null || true

  # ------------------------------------------------------------------ files
  if [ "$remove_data" = "y" ]; then
    info "Deleting $install_dir ..."
    rm -rf "$install_dir"
    ok "All files deleted"
  else
    info "Keeping files at $install_dir (only services were removed)."
  fi

  echo ""
  ok "Uninstall complete."
}

main "$@"
