"""内部文件路径：普通路径用于身份/日志，Windows extended 路径用于 I/O。

CMake/MSVC 参数不经过此转换；其编译工作区独立保持短路径。
"""

from __future__ import annotations

import ntpath
import os
import shutil
import sys
from pathlib import Path
from typing import Protocol, cast


class _WindowsError(Protocol):
    """提供操作系统异常中用于诊断 Windows 路径失败的数值错误码。"""

    winerror: int


def _windows_extended_path(path: str) -> str:
    """将绝对 Windows 路径规范化为 extended 形式（包括 UNC）。"""
    if path.startswith("\\\\?\\UNC\\"):
        path = "\\\\" + path[8:]
    elif path.startswith("\\\\?\\"):
        path = path[4:]
    path = ntpath.normpath(path)
    if not ntpath.isabs(path) or not ntpath.splitdrive(path)[0]:
        raise ValueError(f"Expected an absolute Windows path: {path}")
    return "\\\\?\\UNC\\" + path[2:] if path.startswith("\\\\") else "\\\\?\\" + path


def _normalized_path(path: str | Path) -> Path:
    """展开用户路径并解析绝对位置；对外不泄漏 Windows extended 前缀。"""
    raw = os.path.expanduser(os.fspath(path))
    if sys.platform != "win32":
        return Path(raw).resolve()
    resolved = str(Path(_windows_extended_path(os.path.abspath(raw))).resolve())
    if resolved.startswith("\\\\?\\UNC\\"):
        return Path("\\\\" + resolved[8:])
    return Path(resolved[4:] if resolved.startswith("\\\\?\\") else resolved)


def _filesystem_path(path: str | Path) -> Path:
    """返回适合 Python 文件操作的绝对路径；Linux 不改变路径语义。"""
    if sys.platform == "win32":
        return Path(
            _windows_extended_path(os.path.abspath(os.path.expanduser(os.fspath(path))))
        )
    return Path(path)


def _describe(path: Path) -> str:
    """合并失败阶段、普通路径和底层操作系统错误，生成可定位的 I/O 诊断。"""
    absolute = os.path.abspath(os.fspath(path))
    try:
        target = _filesystem_path(path)
        state = f"exists={target.exists()}, parent_exists={target.parent.exists()}"
    except OSError as error:
        state = f"existence_check_failed={error!r}"
    return f"{absolute} (length={len(absolute)}, {state})"


def _path_failure(
    error: Exception, *, stage: str, destination: Path, source: Path | None = None
) -> None:
    """追加路径诊断而不替换原始异常；诊断失败也不遮盖原始错误。"""
    winerror = (
        cast(_WindowsError, error).winerror
        if sys.platform == "win32" and isinstance(error, OSError)
        else None
    )
    error.add_note(
        f"FlyRuler stage={stage}; "
        + (f"src={_describe(source)}; " if source is not None else "")
        + f"dst={_describe(destination)}; winerror={winerror}"
    )


def _copy_file(source: Path, destination: Path, *, stage: str) -> None:
    """复制文件，失败保留原异常及阶段、实际路径诊断。"""
    src, dst = _filesystem_path(source), _filesystem_path(destination)
    try:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
    except OSError as error:
        _path_failure(error, stage=stage, source=source, destination=destination)
        raise


def _copy_tree(source: Path, destination: Path, *, stage: str) -> None:
    """复制生成源码树，使用与模块发布相同的路径契约。"""
    src, dst = _filesystem_path(source), _filesystem_path(destination)
    try:
        shutil.copytree(src, dst)
    except OSError as error:
        _path_failure(error, stage=stage, source=source, destination=destination)
        raise
