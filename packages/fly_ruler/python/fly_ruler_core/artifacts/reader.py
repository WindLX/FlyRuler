"""按请求读取产物描述、拓扑与文件索引。"""

from __future__ import annotations

import json
from collections.abc import Mapping
from copy import deepcopy
from dataclasses import dataclass, field
from pathlib import Path
from typing import cast

from .manifest import _ManifestIndex
from .types import ArtifactFile, ArtifactKind

__all__ = ["ArtifactReader"]


@dataclass(frozen=True)
class ArtifactReader:
    """按实际消费文件校验的只读产物视图，不导入数值引擎。"""

    path: Path
    """当前格式manifest.json的绝对路径。"""

    _index: _ManifestIndex = field(init=False, repr=False, compare=False)

    def __post_init__(self) -> None:
        """固定根清单快照，保留按需读取文件的边界。"""
        index = _ManifestIndex(self.path)
        object.__setattr__(self, "path", index.path)
        object.__setattr__(self, "_index", index)

    @property
    def metadata(self) -> Mapping[str, object]:
        """返回元数据的独立副本，不暴露索引持有的可变容器。"""
        return deepcopy(self._index.root.metadata)

    @property
    def kind(self) -> ArtifactKind:
        """返回打开时确定的产物类型。"""
        return self._index.root.kind

    def has_file(self, role: str) -> bool:
        """查询依赖图是否声明文件角色，不读取文件内容。

        Args:
            role: 文件角色名称，例如system_ir或model_info。

        Returns:
            是否存在该角色的声明。
        """
        return self._index.lookup(ArtifactFile(role)) is not None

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
        record = self._index.lookup(ArtifactFile(role))
        if record is None:
            raise ValueError(f"Expected one {role} file, found 0: {self.path}")
        path, entry = record
        entry.verify(path)
        return path

    def topology(self) -> Mapping[str, object]:
        """仅读取系统拓扑JSON，不读取计划、载荷或执行后端。

        Returns:
            规范系统IR映射。
        """
        return _read_json_object(self.file("system_ir"), "system_ir")

    def describe(self) -> Mapping[str, object]:
        """仅读取完整部署描述JSON，包含布局、默认值和实际能力。

        Returns:
            包含settings、spaces、initial_values与实际functions能力的映射。
        """
        return _read_json_object(self.file("model_info"), "model_info")


def _read_json_object(path: Path, role: str) -> Mapping[str, object]:
    """读取指定角色并要求 JSON 对象；错误附带角色名，不转换成其他表示。"""
    value: object = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError(f"Artifact {role} must be a JSON object")
    return cast(dict[str, object], value)
