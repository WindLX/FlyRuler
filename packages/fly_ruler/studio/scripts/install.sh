#!/bin/sh
# FlyRuler Studio 用户级安装器：默认从 GitHub Release 下载，也可用 --source 从本地源码安装。
# 统一安装 fr-studio 以及历史命令 fr-plot、fr-graph，三者是同一软件的不同入口。
# Windows 用户从 GitHub Release 手动下载 ZIP。
set -eu

APP=fr-studio
TOOL=studio
COMMANDS="fr-studio fr-plot fr-graph"
REPOSITORY=WindLX/FlyRuler
DEFAULT_PREFIX=${HOME:?HOME is required}/.local
PREFIX=$DEFAULT_PREFIX
BIN_DIR=
VERSION=latest
VERSION_SET=0
SOURCE_DIR=
NO_BUILD=0
UNINSTALL=0
DRY_RUN=0
PREFIX_SET=0
DIR_SET=0
TMP_DIR=
STAGED=

usage() {
  cat <<USAGE
FlyRuler Studio 安装器

用法：$0 [--version VERSION | --source DIR] [--prefix DIR | --dir BIN_DIR] [--uninstall] [--dry-run] [--no-build]

  --version VERSION  选择 GitHub Release 版本；默认 latest
  --source DIR       从本地仓库目录安装：使用 DIR 里已构建的 bin/fr-studio，
                     缺构建产物时先在该目录执行 just build（需要 just、pnpm 与 Deno）
  --no-build         配合 --source：只用已构建好的 bin/fr-studio，不调用构建命令
  --prefix DIR       安装到 DIR/bin；默认 ~/.local
  --dir BIN_DIR      安装到指定可执行文件目录
  --uninstall        删除该目录中的 $COMMANDS，保留缓存和用户数据
  --dry-run          只打印来源与目标路径，不下载、不构建、不写入文件
  --help             显示此帮助

一次安装写出 $COMMANDS 三个命令，它们都指向同一份统一软件。
从本地源码安装时，DIR 可以是 $TOOL 工具目录本身、仓库根目录或 packages/fly_ruler
目录；脚本按 DIR、DIR/packages/fly_ruler/$TOOL、DIR/$TOOL 依次查找，并读取其中的
version.json 报告版本。--version 与 --source 不能同时使用；卸载只按 --prefix/--dir
处理，与当初的安装来源无关。

Windows 用户请从 GitHub Release 手动下载 fr-studio-windows-x86_64.zip。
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

# 先看 DIR 本身，再看工作区布局 DIR/packages/fly_ruler/<tool> 与 DIR/<tool>。
resolve_source() {
  for candidate in "$SOURCE_DIR" "$SOURCE_DIR/packages/fly_ruler/$TOOL" "$SOURCE_DIR/$TOOL"; do
    if [ -f "$candidate/justfile" ] && [ -f "$candidate/version.json" ]; then
      (cd "$candidate" && pwd -P)
      return 0
    fi
  done
  return 1
}

# 源码树里的 version.json 是版本脚本写入的同源事实；读不到就报 unknown。
source_version() {
  found=$(sed -n 's/.*"version"[[:space:]]*:[[:space:]]*"\([^"]*\)".*/\1/p' "$1/version.json" | head -n 1)
  [ -n "$found" ] || found=unknown
  printf '%s\n' "$found"
}

while [ "$#" -gt 0 ]; do
  case "$1" in
    --version)
      [ "$#" -ge 2 ] || fail '--version 需要版本号' 2
      VERSION=$2
      VERSION_SET=1
      shift 2
      ;;
    --source)
      [ "$#" -ge 2 ] || fail '--source 需要目录' 2
      [ -n "$2" ] || fail '--source 目录不能为空' 2
      SOURCE_DIR=$2
      shift 2
      ;;
    --no-build)
      NO_BUILD=1
      shift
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
[ -z "$SOURCE_DIR" ] || [ "$VERSION_SET" -eq 0 ] || fail '--version 与 --source 不能同时使用' 2
[ "$NO_BUILD" -eq 0 ] || [ -n "$SOURCE_DIR" ] || fail '--no-build 只能与 --source 一起用' 2
if [ -z "$BIN_DIR" ]; then BIN_DIR=$PREFIX/bin; fi

# 卸载只处理选定目录里的三个命令；dry-run 同样不删除文件。
if [ "$UNINSTALL" -eq 1 ]; then
  if [ "$DRY_RUN" -eq 1 ]; then
    for command in $COMMANDS; do
      printf '将卸载：%s/%s；用户数据保留。\n' "$BIN_DIR" "$command"
    done
    exit 0
  fi
  for command in $COMMANDS; do
    if [ -f "$BIN_DIR/$command" ]; then
      rm -f "$BIN_DIR/$command"
      printf '已卸载 %s；用户数据保留。\n' "$BIN_DIR/$command"
    else
      printf '%s 不存在，无需卸载。\n' "$BIN_DIR/$command"
    fi
  done
  exit 0
fi

STAGE_DIR=
SOURCE_ROOT=
if [ -n "$SOURCE_DIR" ]; then
  [ -d "$SOURCE_DIR" ] || fail "源码目录不存在：$SOURCE_DIR" 2
  SOURCE_ROOT=$(resolve_source) ||
    fail "在 $SOURCE_DIR 里找不到 $TOOL 工具目录（需要同时含 justfile 与 version.json）。" 2
  STAGE_DIR=$SOURCE_ROOT/bin
  VERSION=$(source_version "$SOURCE_ROOT")
  if [ "$DRY_RUN" -eq 1 ]; then
    if [ -f "$STAGE_DIR/fr-studio" ]; then
      printf '将从源码安装：%s（版本 %s）\n' "$STAGE_DIR/fr-studio" "$VERSION"
    else
      printf '将从源码构建：%s（版本 %s）\n' "$SOURCE_ROOT" "$VERSION"
    fi
    for command in $COMMANDS; do
      printf '可执行文件：%s/%s\n' "$BIN_DIR" "$command"
    done
    exit 0
  fi
  # 已经构建过就直接用；否则现场构建，--no-build 时明确拒绝。
  if [ ! -f "$STAGE_DIR/fr-studio" ]; then
    if [ "$NO_BUILD" -eq 1 ]; then
      fail "没有找到已构建的 $STAGE_DIR/fr-studio；先在 $SOURCE_ROOT 执行 just build，或去掉 --no-build。"
    fi
    command -v just >/dev/null 2>&1 ||
      fail "找不到 just 命令，无法构建 $SOURCE_ROOT；可先手动执行 just build 再配合 --no-build。"
    printf '构建源码：%s\n' "$SOURCE_ROOT"
    (cd "$SOURCE_ROOT" && just build) || fail "构建失败：$SOURCE_ROOT"
    [ -f "$STAGE_DIR/fr-studio" ] || fail "构建完成后仍未找到 $STAGE_DIR/fr-studio。"
  fi
else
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
    for command in $COMMANDS; do
      printf '可执行文件：%s/%s\n' "$BIN_DIR" "$command"
    done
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
  STAGE_DIR=$TMP_DIR/$APP
  [ -f "$STAGE_DIR/fr-studio" ] || fail "archive 缺少 $APP/fr-studio。"
fi

mkdir -p "$BIN_DIR" || fail "无法建立安装目录：$BIN_DIR"
# 逐个命令在目标目录准备新文件后再原子替换，保留旧版本直到准备成功。
for command in $COMMANDS; do
  candidate=$STAGE_DIR/$command
  [ -f "$candidate" ] || fail "缺少可执行文件：$candidate"
  STAGED=$BIN_DIR/.$command.tmp.$$
  cp "$candidate" "$STAGED" || fail '无法复制可执行文件。'
  chmod 755 "$STAGED" || fail '无法设置可执行权限。'
  mv -f "$STAGED" "$BIN_DIR/$command" || fail '无法替换安装文件。'
done
if [ -n "$SOURCE_ROOT" ]; then
  printf '已从源码安装 %s 到 %s（版本 %s）\n' "$COMMANDS" "$BIN_DIR" "$VERSION"
else
  printf '已安装 %s 到 %s\n' "$COMMANDS" "$BIN_DIR"
fi
case ":${PATH:-}:" in *:"$BIN_DIR":*) ;; *) printf '请将 %s 加入 PATH。\n' "$BIN_DIR" ;; esac
