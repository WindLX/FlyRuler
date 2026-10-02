#!/bin/sh
# FlyRuler Graph 用户级安装器。Windows 用户从 GitHub Release 手动下载 ZIP。
set -eu

APP=fr-graph
REPOSITORY=WindLX/FlyRuler
DEFAULT_PREFIX=${HOME:?HOME is required}/.local
PREFIX=$DEFAULT_PREFIX
BIN_DIR=
VERSION=latest
UNINSTALL=0
DRY_RUN=0
PREFIX_SET=0
DIR_SET=0
TMP_DIR=
STAGED=

usage() {
  cat <<USAGE
FlyRuler Graph 安装器

用法：$0 [--version VERSION] [--prefix DIR | --dir BIN_DIR] [--uninstall] [--dry-run]

  --version VERSION  选择 GitHub Release 版本；默认 latest
  --prefix DIR       安装到 DIR/bin；默认 ~/.local/bin
  --dir BIN_DIR      安装到指定可执行文件目录
  --uninstall        删除该目录中的 fr-graph，保留缓存和用户数据
  --dry-run          显示下载地址和目标路径，不下载或写入文件
  --help             显示此帮助

Windows 用户请从 GitHub Release 手动下载 fr-graph-windows-x86_64.zip。
USAGE
}

fail() {
  printf 'install-%s: %s\n' "$APP" "$1" >&2
  exit "${2:-1}"
}

cleanup() {
  [ -z "$STAGED" ] || rm -f "$STAGED"
  if [ -n "$TMP_DIR" ] && [ -d "$TMP_DIR" ]; then
    rm -rf "$TMP_DIR"
  fi
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --version)
      [ "$#" -ge 2 ] || fail '--version 需要版本号' 2
      VERSION=$2
      shift 2
      ;;
    --prefix)
      [ "$#" -ge 2 ] || fail '--prefix 需要目录' 2
      [ -n "$2" ] || fail '--prefix 目录不能为空' 2
      PREFIX=$2
      PREFIX_SET=1
      shift 2
      ;;
    --dir)
      [ "$#" -ge 2 ] || fail '--dir 需要目录' 2
      [ -n "$2" ] || fail '--dir 目录不能为空' 2
      BIN_DIR=$2
      DIR_SET=1
      shift 2
      ;;
    --uninstall)
      UNINSTALL=1
      shift
      ;;
    --dry-run)
      DRY_RUN=1
      shift
      ;;
    --help|-h)
      usage
      exit 0
      ;;
    *)
      fail "未知选项：$1" 2
      ;;
  esac
done

[ "$PREFIX_SET" -eq 0 ] || [ "$DIR_SET" -eq 0 ] || fail '--prefix 与 --dir 不能同时使用' 2
if [ -z "$BIN_DIR" ]; then BIN_DIR=$PREFIX/bin; fi

# 卸载只处理选定目录里的程序；dry-run 同样不删除文件。
if [ "$UNINSTALL" -eq 1 ]; then
  if [ "$DRY_RUN" -eq 1 ]; then
    printf '将卸载：%s/%s；用户数据保留。\n' "$BIN_DIR" "$APP"
    exit 0
  fi
  if [ -f "$BIN_DIR/$APP" ]; then
    rm -f "$BIN_DIR/$APP"
    printf '已卸载 %s；用户数据保留。\n' "$BIN_DIR/$APP"
  else
    printf '%s 不存在，无需卸载。\n' "$BIN_DIR/$APP"
  fi
  exit 0
fi

# Release 使用统一平台名；此脚本仅安装 Linux/macOS 的原生 archive。
case "$(uname -s)" in
  Linux) OS=linux ;;
  Darwin) OS=macos ;;
  MINGW*|MSYS*|CYGWIN*) fail 'Windows 请手动下载 Release ZIP。' ;;
  *) fail "不支持的操作系统：$(uname -s)" ;;
esac
case "$(uname -m)" in
  x86_64|amd64) ARCH=x86_64 ;;
  aarch64|arm64) ARCH=arm64 ;;
  *) fail "不支持的处理器架构：$(uname -m)" ;;
esac
ASSET=$APP-$OS-$ARCH.tar.gz
case "$VERSION" in
  latest) URL=https://github.com/$REPOSITORY/releases/latest/download/$ASSET ;;
  *[!A-Za-z0-9._-]*) fail '版本只能包含字母、数字、点、下划线和连字符。' 2 ;;
  *) URL=https://github.com/$REPOSITORY/releases/download/$VERSION/$ASSET ;;
esac

[ -n "$VERSION" ] || fail '--version 不能为空' 2
if [ "$DRY_RUN" -eq 1 ]; then
  printf '将下载：%s\n' "$URL"
  printf '可执行文件：%s/%s\n' "$BIN_DIR" "$APP"
  exit 0
fi
# 下载与解压在临时目录完成；失败和中断也会清理，不修改现有安装。
TMP_DIR=$(mktemp -d "${TMPDIR:-/tmp}/install-$APP.XXXXXX") || fail '无法建立临时目录。'
trap cleanup 0
trap 'exit 129' HUP
trap 'exit 130' INT
trap 'exit 143' TERM
ARCHIVE=$TMP_DIR/$ASSET
curl -fLsS --retry 2 "$URL" -o "$ARCHIVE" || fail "下载失败：$URL"
tar -xzf "$ARCHIVE" -C "$TMP_DIR" || fail '无法解压 Release archive。'
BINARY=$TMP_DIR/$APP/$APP
[ -f "$BINARY" ] || fail "archive 缺少 $APP/$APP。"
mkdir -p "$BIN_DIR" || fail "无法建立安装目录：$BIN_DIR"
# 在目标目录准备新程序后再原子替换，保留旧版本直到准备成功。
STAGED=$BIN_DIR/.$APP.tmp.$$
cp "$BINARY" "$STAGED" || fail '无法复制可执行文件。'
chmod 755 "$STAGED" || fail '无法设置可执行权限。'
mv -f "$STAGED" "$BIN_DIR/$APP" || fail '无法替换安装文件。'
printf '已安装 %s 到 %s\n' "$APP" "$BIN_DIR/$APP"
case ":${PATH:-}:" in *:"$BIN_DIR":*) ;; *) printf '请将 %s 加入 PATH。\n' "$BIN_DIR" ;; esac
