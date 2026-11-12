"""封口的 Rust 声明与独立源资产交接。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fly_ruler_core._core import PySystemIr

    from .assets import SourceAssets

__all__ = ["ModelDeclaration"]


@dataclass(frozen=True)
class ModelDeclaration:
    """准备阶段的完整输入，不保留 builder 或 Python 回调。

    Args:
        ir: builder.finalize 返回的只读 Rust IR，含已声明的算子契约。
        assets: 封口 IR 实际引用的独立源资产快照。
        build_stats: 声明预算的只读统计，不影响模型含义。
    """

    ir: PySystemIr
    """只读 Rust 声明；查询得到的 Python 投影与内部结构隔离。"""
    assets: SourceAssets
    """声明拥有的不可写数值资产。"""

    build_stats: Mapping[str, int] = field(default_factory=dict, compare=False)
    """声明预算统计，不参与模型语义身份。"""

    def __post_init__(self) -> None:
        """隔离传入的统计映射。"""
        object.__setattr__(
            self, "build_stats", MappingProxyType(dict(self.build_stats))
        )

    @property
    def name(self) -> str:
        """返回根系统名。"""
        return self.ir.name
