"""模型准备阶段固定的后端无关表达式根及执行切片。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from types import MappingProxyType
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fly_ruler_core._core import PyCompiledPlan, PyExecutionSlice

__all__ = ["ExpressionRoot", "ModelAnalysis"]


@dataclass(frozen=True, order=True)
class ExpressionRoot:
    """以所属 Block、根类别和声明名唯一标识逻辑表达式根。"""

    block_path: str
    """Block 完整路径。"""
    kind: str
    """计划根类别；不同类别的同名根不合并。"""
    name: str
    """该类别内的声明名称。"""

    @property
    def path(self) -> str:
        """返回便于展示的声明路径；唯一身份还包含 kind。"""
        return f"{self.block_path}::{self.name}"


@dataclass(frozen=True)
class ModelAnalysis:
    """不依赖目标或裁切选项的完整根集合与逐入口依赖切片。"""

    roots: frozenset[ExpressionRoot]
    """全部逻辑表达式根，不代表低层节点或指令数量。"""
    entries: Mapping[str, frozenset[ExpressionRoot]]
    """计划入口及其依赖根；不可被目标策略修改。"""

    def __post_init__(self) -> None:
        """固定集合映射，并拒绝引用模型外表达式根的切片。"""
        entries = {key: frozenset(value) for key, value in self.entries.items()}
        if any(not selected <= self.roots for selected in entries.values()):
            raise ValueError("Execution slice refers to unknown expression roots")
        object.__setattr__(self, "entries", MappingProxyType(entries))

    @classmethod
    def _from_plan(cls, plan: PyCompiledPlan) -> ModelAnalysis:
        """准备或恢复时提取计划事实，不执行目标生成策略。"""
        roots: set[ExpressionRoot] = set()
        for path, program in plan.block_programs.items():
            for kind, names in (
                ("state_outputs", program.state_outputs),
                ("input_outputs", program.input_outputs),
                ("effects", program.effects),
            ):
                roots.update(ExpressionRoot(path, kind, name) for name in names)
            for kind, values in (
                ("dynamics", program.dynamics_entries),
                ("next_step", program.next_step_entries),
                ("constraints", program.constraint_entries),
            ):
                roots.update(ExpressionRoot(path, kind, value.name) for value in values)
        slices: tuple[tuple[str, PyExecutionSlice], ...] = (
            ("continuous", plan.continuous_slice),
            ("dynamics", plan.dynamics_slice),
            ("transition", plan.transition_slice),
            ("start_transition", plan.start_transition_slice),
            ("end_transition", plan.end_transition_slice),
            ("constraint", plan.constraint_slice),
            ("observation", plan.observation_slice),
        )
        if plan.has_output_slice:
            slices += (("observe", plan.output_slice),)
        return cls(
            frozenset(roots),
            {
                entry: frozenset(
                    ExpressionRoot(block.block_path, kind, name)
                    for block in execution.blocks
                    for kind, names in (
                        ("state_outputs", block.state_outputs),
                        ("input_outputs", block.input_outputs),
                        ("dynamics", block.dynamics),
                        ("next_step", block.next_step),
                        ("constraints", block.constraints),
                        ("effects", block.effects),
                    )
                    for name in names
                )
                for entry, execution in slices
            },
        )
