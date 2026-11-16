"""生成时固定的逻辑根裁切结果，与运行实例和操作耗时无关。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from fly_ruler_core.model.analysis import ExpressionRoot, ModelAnalysis

__all__ = ["EntryOptimization", "OptimizationReport"]


@dataclass(frozen=True)
class EntryOptimization:
    """一个计划入口实际采用的策略和保留根；不是底层节点统计。"""

    entry: str
    """计划入口名称，例如 dynamics、transition 或 observe。"""
    strategy: Literal["all", "slice"]
    """all 保留所有根，slice 按该入口的依赖闭包裁切。"""
    total: int
    """模型全部逻辑表达式根的数量。"""
    roots: tuple[ExpressionRoot, ...]
    """此入口实际保留的根，按完整身份排序。"""

    @property
    def retained(self) -> int:
        """返回实际保留的逻辑根数量。"""
        return len(self.roots)


@dataclass(frozen=True)
class OptimizationReport:
    """确定目标的裁切事实；observe 即使关闭全局裁切仍使用依赖切片。"""

    enabled: bool
    """生成时是否启用了可选的全局依赖裁切。"""
    removed_roots: tuple[ExpressionRoot, ...]
    """所有入口均未保留的逻辑根；不是整个分支或 Block。"""
    entries: tuple[EntryOptimization, ...]
    """实际生成策略的逐计划入口结果。"""

    @classmethod
    def _from_analysis(
        cls, analysis: ModelAnalysis, *, enabled: bool
    ) -> OptimizationReport:
        """生成阶段固定有效策略；恢复与 bind 不调用此方法。"""
        retained: set[ExpressionRoot] = set()
        entries = []
        for entry, selected in analysis.entries.items():
            sliced = enabled or entry == "observe"
            roots = selected if sliced else analysis.roots
            retained.update(roots)
            entries.append(
                EntryOptimization(
                    entry,
                    "slice" if sliced else "all",
                    len(analysis.roots),
                    tuple(sorted(roots)),
                )
            )
        return cls(enabled, tuple(sorted(analysis.roots - retained)), tuple(entries))
