"""按请求读取产物描述、拓扑与文件索引。"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import cast

from fly_ruler_core._filesystem import _normalized_path

from .manifest import _read_manifest

__all__ = ["ArtifactReader"]


@dataclass(frozen=True)
class ArtifactReader:
    """按实际消费文件校验的只读产物视图，不导入数值引擎。"""

    path: Path
    """当前格式manifest.json的绝对路径。"""

    def __post_init__(self) -> None:
        """规范化清单位置并检查格式，不解码计划或装载数值后端。"""
        path = _normalized_path(self.path)
        path = path if path.name == "manifest.json" else path / "manifest.json"
        _read_manifest(path)
        object.__setattr__(self, "path", path)

    @property
    def metadata(self) -> Mapping[str, object]:
        """返回清单元数据，不读取执行文件。"""
        return cast(dict[str, object], _read_manifest(self.path)["metadata"])

    @property
    def kind(self) -> str:
        """返回外部产物或内部阶段种类。"""
        return cast(str, _read_manifest(self.path)["kind"])

    def _entries(self, role: str) -> dict[Path, Mapping[str, object]]:
        """在依赖闭包中按文件角色收集声明；共享依赖只遍历一次，循环依赖失败。"""
        matches: dict[Path, Mapping[str, object]] = {}
        active: set[Path] = set()
        visited: set[Path] = set()

        def visit(path: Path) -> None:
            """沿规范清单路径遍历依赖，分别记录活动路径和已完成路径以发现环。"""
            path = _normalized_path(path)
            if path in active:
                raise ValueError(f"Artifact dependency cycle detected: {path}")
            if path in visited:
                return
            raw = _read_manifest(path)
            active.add(path)
            files = cast(dict[str, object], raw["files"])
            entry = files.get(role)
            if entry is not None:
                if not isinstance(entry, dict) or not isinstance(
                    entry.get("path"), str
                ):
                    raise ValueError(f"Invalid artifact file role {role}: {path}")
                matches[_normalized_path(path.parent / entry["path"])] = entry
            for relative in cast(dict[str, object], raw["dependencies"]).values():
                if not isinstance(relative, str):
                    raise ValueError(f"Invalid artifact dependency: {path}")
                visit(path.parent / relative)
            active.remove(path)
            visited.add(path)

        visit(self.path)
        return matches

    def has_file(self, role: str) -> bool:
        """查询依赖图是否声明文件角色，不读取文件内容。

        Args:
            role: 文件角色名称，例如system_ir或model_info。

        Returns:
            是否存在该角色的声明。
        """
        return bool(self._entries(role))

    def file(self, role: str) -> Path:
        """校验唯一角色文件的大小与摘要并返回路径。

        Args:
            role: 文件角色名称，可传ArtifactFile枚举。

        Returns:
            通过完整性校验的唯一文件路径。

        Raises:
            ValueError: 文件角色缺失、重复或内容校验失败。
            FileNotFoundError: 声明文件在磁盘上缺失。
        """
        matches = self._entries(role)
        if len(matches) != 1:
            raise ValueError(
                f"Expected one {role} file, found {len(matches)}: {self.path}"
            )
        path, entry = next(iter(matches.items()))
        data = path.read_bytes()
        if len(data) != entry.get("size") or hashlib.sha256(
            data
        ).hexdigest() != entry.get("checksum"):
            raise ValueError(f"Artifact checksum mismatch: {path}")
        return path

    def _json(self, role: str) -> Mapping[str, object]:
        """读取指定角色并要求 JSON 对象；错误附带角色名，不转换成其他表示。"""
        value: object = json.loads(self.file(role).read_text(encoding="utf-8"))
        if not isinstance(value, dict):
            raise ValueError(f"Artifact {role} must be a JSON object")
        return cast(dict[str, object], value)

    def topology(self) -> Mapping[str, object]:
        """仅读取系统拓扑JSON，不读取计划、载荷或执行后端。

        Returns:
            规范系统IR映射。
        """
        return self._json("system_ir")

    def describe(self) -> Mapping[str, object]:
        """仅读取完整部署描述JSON，包含布局、默认值和实际能力。

        Returns:
            包含settings、spaces、initial_values与实际functions能力的映射。
        """
        return self._json("model_info")
