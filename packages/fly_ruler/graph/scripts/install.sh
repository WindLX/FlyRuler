#!/usr/bin/env bash
set -euo pipefail

BOLD="\033[1m"
GREEN="\033[32m"
YELLOW="\033[33m"
RED="\033[31m"
RESET="\033[0m"

APP_NAME="fr-graph"
CACHE_DIR="${HOME}/.cache/${APP_NAME}"

log()  { printf "${GREEN}✓${RESET} %s\n" "$*"; }
warn() { printf "${YELLOW}⚠${RESET} %s\n" "$*"; }
err()  { printf "${RED}✗${RESET} %s\n" "$*"; }

usage() {
  printf "%b%s installer%b\n\n" "$BOLD" "$APP_NAME" "$RESET"
  printf "Usage: %s [--uninstall]\n" "$0"
  printf "\n  --uninstall  Remove %s from the system\n" "$APP_NAME"
  printf "\nInstalls %s binary to a directory in your PATH.\n" "$APP_NAME"
  printf "Priority: ~/.local/bin (if in PATH) → /usr/local/bin (may require sudo)\n"
}

find_install_dir() {
  local local_bin="${HOME}/.local/bin"
  if echo "$PATH" | tr ':' '\n' | grep -qxF "$local_bin"; then
    echo "$local_bin"
    return
  fi

  if [ -w /usr/local/bin ]; then
    echo /usr/local/bin
    return
  fi

  echo "$local_bin"
}

do_install() {
  local script_dir
  script_dir="$(cd "$(dirname "$0")" && pwd)"
  local bin_dir
  bin_dir="$(find_install_dir)"
  local binary_src

  case "$(uname -s)" in
    Linux|Darwin)
      binary_src="${script_dir}/../bin/${APP_NAME}"
      ;;
    MINGW*|MSYS*|CYGWIN*)
      err "Windows detected. Use fr-graph.exe directly or run install from WSL."
      exit 1
      ;;
    *)
      err "Unsupported platform: $(uname -s)"
      exit 1
      ;;
  esac

  if [ ! -f "$binary_src" ]; then
    err "Binary not found at ${binary_src}"
    printf "\n  Build it first:\n"
    printf "    pnpm build && deno task compile\n"
    exit 1
  fi

  mkdir -p "$bin_dir"

  if [ ! -w "$bin_dir" ]; then
    warn "Need sudo to install to ${bin_dir}"
    sudo cp "$binary_src" "${bin_dir}/${APP_NAME}"
    sudo chmod +x "${bin_dir}/${APP_NAME}"
  else
    cp "$binary_src" "${bin_dir}/${APP_NAME}"
    chmod +x "${bin_dir}/${APP_NAME}"
  fi

  log "Installed ${APP_NAME} → ${bin_dir}/${APP_NAME}"

  if ! echo "$PATH" | tr ':' '\n' | grep -qxF "$bin_dir"; then
    warn "${bin_dir} is not in your PATH."
    printf "\n  Add this to your shell config:\n"
    printf "    ${BOLD}export PATH=\"${bin_dir}:\$PATH\"${RESET}\n"
  fi

  printf "\n  ${BOLD}Usage:${RESET}\n"
  printf "    cd /path/to/model && ${APP_NAME} serve\n"
  printf "    ${APP_NAME} serve --artifact /path/to/build/flyruler --port 18001\n"
}

do_uninstall() {
  local removed=0

  for dir in "${HOME}/.local/bin" /usr/local/bin; do
    local target="${dir}/${APP_NAME}"
    if [ -f "$target" ]; then
      if [ -w "$dir" ]; then
        rm -f "$target"
      else
        sudo rm -f "$target"
      fi
      log "Removed ${target}"
      removed=1
      break
    fi
  done

  if [ "$removed" -eq 0 ]; then
    warn "${APP_NAME} not found in ~/.local/bin or /usr/local/bin"
  fi

  if [ -d "$CACHE_DIR" ]; then
    warn "Cache directory still exists: ${CACHE_DIR}"
    printf "  Remove it with: rm -rf ${CACHE_DIR}\n"
  fi
}

if [ "${1:-}" = "--uninstall" ]; then
  do_uninstall
elif [ "${1:-}" = "--help" ] || [ "${1:-}" = "-h" ]; then
  usage
else
  do_install
fi
