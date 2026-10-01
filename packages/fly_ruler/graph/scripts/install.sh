#!/usr/bin/env bash
set -euo pipefail

BOLD="\033[1m"
GREEN="\033[32m"
YELLOW="\033[33m"
RED="\033[31m"
RESET="\033[0m"

APP_NAME="fr-graph"
CACHE_DIR="${HOME}/.cache/${APP_NAME}"
DEFAULT_BIN_DIR="${HOME}/.local/bin"
SYSTEM_BIN_DIR="/usr/local/bin"

# 未显式指定输出目录时按此顺序查找编译产物：
# 1. `deno task compile` 经 scripts/build_tools.py graph 写入的 wheel 数据目录；
# 2. `deno compile -o bin/fr-graph` 或 `deno task compile:windows` 写出的本地 bin 目录。
WHEEL_SCRIPT_DIR="../../build/wheel-data/scripts"
LOCAL_BIN_DIR="../bin"

INSTALL_DIR=""
USE_SYSTEM_DIR=""
MODE="install"

log()  { printf "${GREEN}✓${RESET} %s\n" "$*"; }
warn() { printf "${YELLOW}⚠${RESET} %s\n" "$*"; }
err()  { printf "${RED}✗${RESET} %s\n" "$*"; }

usage() {
  printf "%b%s installer%b\n\n" "$BOLD" "$APP_NAME" "$RESET"
  printf "Usage: %s [--dir <path>] [--system] [--uninstall]\n" "$0"
  printf "\n  --dir <path>  Install into <path> instead of the default\n"
  printf "  --system      Install into %s (may require sudo)\n" "$SYSTEM_BIN_DIR"
  printf "  --uninstall   Remove %s from the system\n" "$APP_NAME"
  printf "  --help        Print this help\n"
  printf "\nDefault target: %s\n" "$DEFAULT_BIN_DIR"
  printf "Falls back to %s only when %s is not writable (may require sudo).\n" \
    "$SYSTEM_BIN_DIR" "$DEFAULT_BIN_DIR"
  printf "The target directory is added to PATH instructions when it is missing.\n"
}

# 解析目标安装目录：显式 --dir 优先，其次 --system，否则默认 ~/.local/bin。
find_install_dir() {
  if [ -n "$INSTALL_DIR" ]; then
    echo "$INSTALL_DIR"
    return
  fi

  if [ -n "$USE_SYSTEM_DIR" ]; then
    echo "$SYSTEM_BIN_DIR"
    return
  fi

  # ~/.local/bin 是文档承诺的默认目标；仅在确实不可写时才退回 /usr/local/bin。
  mkdir -p "$DEFAULT_BIN_DIR" 2>/dev/null || true
  if [ -w "$DEFAULT_BIN_DIR" ]; then
    echo "$DEFAULT_BIN_DIR"
    return
  fi

  echo "$SYSTEM_BIN_DIR"
}

# 按优先级返回实际存在的编译产物路径；都不存在时返回非零。
find_binary() {
  local script_dir="$1"
  local candidates=(
    "${script_dir}/${WHEEL_SCRIPT_DIR}/${APP_NAME}"
    "${script_dir}/${LOCAL_BIN_DIR}/${APP_NAME}"
  )

  local candidate
  for candidate in "${candidates[@]}"; do
    if [ -f "$candidate" ]; then
      echo "$candidate"
      return 0
    fi
  done

  return 1
}

do_install() {
  local script_dir
  script_dir="$(cd "$(dirname "$0")" && pwd)"
  local bin_dir
  bin_dir="$(find_install_dir)"
  local binary_src

  case "$(uname -s)" in
    Linux|Darwin)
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

  if ! binary_src="$(find_binary "$script_dir")"; then
    err "Binary not found. Checked:"
    printf "    %s\n" "${script_dir}/${WHEEL_SCRIPT_DIR}/${APP_NAME}"
    printf "    %s\n" "${script_dir}/${LOCAL_BIN_DIR}/${APP_NAME}"
    printf "\n  Build it first:\n"
    printf "    pnpm build && deno task compile\n"
    exit 1
  fi

  if [ ! -d "$bin_dir" ]; then
    if [ -w "$(dirname "$bin_dir")" ]; then
      mkdir -p "$bin_dir"
    else
      warn "Need sudo to create ${bin_dir}"
      sudo mkdir -p "$bin_dir"
    fi
  fi

  if [ ! -w "$bin_dir" ]; then
    warn "Need sudo to install to ${bin_dir}"
    sudo cp "$binary_src" "${bin_dir}/${APP_NAME}"
    sudo chmod +x "${bin_dir}/${APP_NAME}"
  else
    cp "$binary_src" "${bin_dir}/${APP_NAME}"
    chmod +x "${bin_dir}/${APP_NAME}"
  fi

  log "Installed ${APP_NAME} → ${bin_dir}/${APP_NAME}"
  printf "  Source: %s\n" "$binary_src"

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
  local search_dirs=("${DEFAULT_BIN_DIR}" "${SYSTEM_BIN_DIR}")

  if [ -n "$INSTALL_DIR" ]; then
    search_dirs=("$INSTALL_DIR")
  fi

  local dir target
  for dir in "${search_dirs[@]}"; do
    target="${dir}/${APP_NAME}"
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
    warn "${APP_NAME} not found in ${search_dirs[*]}"
  fi

  if [ -d "$CACHE_DIR" ]; then
    warn "Cache directory still exists: ${CACHE_DIR}"
    printf "  Remove it with: rm -rf ${CACHE_DIR}\n"
  fi
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --uninstall)
      MODE="uninstall"
      shift
      ;;
    --dir)
      if [ "$#" -lt 2 ]; then
        err "--dir requires a path"
        exit 2
      fi
      INSTALL_DIR="$2"
      shift 2
      ;;
    --dir=*)
      INSTALL_DIR="${1#--dir=}"
      shift
      ;;
    --system)
      USE_SYSTEM_DIR="1"
      shift
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      err "Unknown option: $1"
      usage
      exit 2
      ;;
  esac
done

if [ "$MODE" = "uninstall" ]; then
  do_uninstall
else
  do_install
fi
