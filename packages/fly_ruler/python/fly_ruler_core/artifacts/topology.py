"""只读取模型拓扑，不打开执行计划、生成源码、DLL 或数值资产。"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from pathlib import Path
from typing import cast

from .._paths import filesystem_path, normalized_path
from .manifest import read_manifest


def read_topology(path: str | Path) -> Mapping[str, object]:
    """沿明确产物的依赖读取唯一系统拓扑，并校验其声明的长度和摘要。

    Args:
        path: 当前格式的产物目录或 manifest.json，不接受构建搜索目录。

    Returns:
        系统 IR JSON 对象；不包含单独存储的数值载荷。

    Raises:
        FileNotFoundError: 清单或拓扑文件缺失。
        ValueError: 格式错误、依赖环、拓扑歧义或完整性校验失败。
    """
    resolved = normalized_path(path)
    manifest = resolved if resolved.is_file() else resolved / "manifest.json"
    active: set[Path] = set()
    visited: set[Path] = set()
    systems: dict[Path, dict[str, object]] = {}

    def visit(current: Path) -> None:
        current = normalized_path(current)
        if current in active:
            raise ValueError(f"Artifact dependency cycle detected: {current}")
        if current in visited:
            return
        raw = read_manifest(current)
        files = cast(dict[str, object], raw["files"])
        if raw["kind"] in {"system", "bundle"}:
            entry = files.get("system_ir")
            if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
                raise ValueError(f"Artifact has no system topology: {current}")
            target = normalized_path(current.parent / entry["path"])
            systems[target] = cast(dict[str, object], entry)
        else:
            active.add(current)
            for relative in cast(dict[str, object], raw["dependencies"]).values():
                if not isinstance(relative, str):
                    raise ValueError(f"Invalid artifact dependency in {current}")
                visit(current.parent / relative)
            active.remove(current)
        visited.add(current)

    visit(manifest)
    if len(systems) != 1:
        raise ValueError(
            f"Expected one system topology, found {len(systems)}: {manifest}"
        )
    target, entry = next(iter(systems.items()))
    size, checksum = entry.get("size"), entry.get("checksum")
    if not isinstance(size, int) or not isinstance(checksum, str):
        raise ValueError(f"Incomplete system topology file entry: {target}")
    content = filesystem_path(target).read_bytes()
    if len(content) != size or hashlib.sha256(content).hexdigest() != checksum:
        raise ValueError(f"Artifact checksum mismatch: {target}")
    result: object = json.loads(content)
    if not isinstance(result, dict):
        raise ValueError(f"System topology must be a JSON object: {target}")
    return cast(dict[str, object], result)
