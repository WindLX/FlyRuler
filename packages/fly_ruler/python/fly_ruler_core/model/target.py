"""定义与运行工厂分离的确定目标事实。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from types import MappingProxyType

__all__ = ["TargetKind", "TargetDescription"]


class TargetKind(StrEnum):
    """模型产物使用的运行目标类别。"""

    PYTHON = "python"
    """由 Python 后端运行。"""
    NATIVE = "native"
    """由标量 native 扩展运行。"""
    NATIVE_BATCH = "native_batch"
    """由固定批量大小的 native 扩展运行。"""


@dataclass(frozen=True)
class TargetDescription:
    """记录编译模型的目标、后端和可选缓存身份。"""

    kind: TargetKind
    """运行目标类别。"""
    backend: str
    """生成函数所用的数组 backend 名称。"""
    key: str
    """确定目标 artifact 的语义内容键。"""
    batch_size: int | None = None
    """批量目标的固定大小；非批量目标为 `None`。"""

    backend_options: Mapping[str, str] = field(default_factory=dict)
    """已确定的后端数值选项。"""
    native_options: Mapping[str, str | int | None] = field(default_factory=dict)
    """native 的构建类型、资源模式、线程等目标设置。"""
    abi: Mapping[str, str] = field(default_factory=dict)
    """保存的运行平台、机器架构与 Python ABI 要求。"""
    observe_available: bool = True
    """该目标是否提供当前输出观测入口。"""

    def __post_init__(self) -> None:
        """快照后端选项、原生有效设置和 ABI 顶层映射，固定恢复后的目标事实。"""
        object.__setattr__(
            self, "backend_options", MappingProxyType(dict(self.backend_options))
        )
        object.__setattr__(
            self, "native_options", MappingProxyType(dict(self.native_options))
        )
        object.__setattr__(self, "abi", MappingProxyType(dict(self.abi)))
        if self.kind in (TargetKind.NATIVE_BATCH,):
            if self.batch_size is None or self.batch_size < 1:
                raise ValueError("native batch provenance requires batch_size >= 1")
        elif self.batch_size is not None:
            raise ValueError("batch_size is only valid for batch provenance")
