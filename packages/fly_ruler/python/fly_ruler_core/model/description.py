"""定义后端无关的模型布局与状态/切空间配对。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from types import MappingProxyType
from typing import TYPE_CHECKING, cast

from .types import DType, ManifoldType, SO3Representation

if TYPE_CHECKING:
    from fly_ruler_core._core import (
        PyCompiledPlan,
        PyExecutionSlice,
        PyVariableRefPlan,
        PyVariableSpacePlan,
    )

__all__ = [
    "ModelDescription",
    "VariableInfo",
    "VariableSpaceDescription",
    "StatePairInfo",
    "EntryOptimization",
    "OptimizationReport",
    "RemovedBranch",
]


@dataclass(frozen=True)
class VariableInfo:
    """一个已编译变量的用户可见元数据。

    Args:
        name: 变量短名称，重名时由所属路径限定。
        path: 变量完整路径，是唯一身份。
        kind: 变量空间类别，取自编译计划。
        dim: 声明维度，标量为单元素元组。
        unit: 物理单位，未知时为空字符串。
        description: 变量用途说明。
        has_default: 是否声明了默认值。数值默认值由参数视图的 `default()` 提供。
        manifold: 流形类型，非流形变量为 `None`。
        representation: SO3 状态的表示方式，非 SO3 变量为 `None`。
        dtype: Float/Bool 逻辑类型；不是目标的数值存储精度。
    """

    name: str
    """变量短名称，重名时由所属路径限定。"""

    path: str
    """变量完整路径，是唯一身份。"""

    kind: str
    """变量空间类别，取自编译计划。"""

    dim: tuple[int, ...]
    """声明维度，标量为单元素元组。"""

    unit: str
    """物理单位，未知时为空字符串。"""

    description: str
    """变量用途说明。"""

    start: int
    """在所属扁平向量中的起始下标。"""

    size: int
    """占用的标量个数。"""

    has_default: bool
    """是否声明了默认值。"""

    manifold: ManifoldType | None = None
    """流形类型，非流形变量为 `None`。"""

    representation: SO3Representation | None = None
    """SO3 状态的表示方式，非 SO3 变量为 `None`。"""

    dtype: DType = "Float"
    """声明或表达式的逻辑类型；混合诊断缓冲区仍使用目标约定的浮点存储。"""

    @property
    def stop(self) -> int:
        """扁平向量切片的结束下标（不含）。"""
        return self.start + self.size

    @property
    def slice(self) -> slice:
        """变量在所属扁平向量中的半开区间。"""
        return slice(self.start, self.stop)


def _variable_infos(refs: list[PyVariableRefPlan]) -> tuple[VariableInfo, ...]:
    """按规范计划顺序投影变量维数与偏移，重名短名称由完整路径区分。"""
    raw_names = [ref.name for ref in refs]
    duplicate_names = {name for name in raw_names if raw_names.count(name) > 1}
    infos: list[VariableInfo] = []
    for ref in refs:
        name = ref.name
        if name in duplicate_names:
            owner, name = (
                ref.path.rsplit("::", 1) if "::" in ref.path else ("", ref.path)
            )
            parts = owner.split(".") if owner else []
            if parts and parts[0] == "Root":
                parts = parts[1:]
            name = f"{'.'.join(parts)}.{name}" if parts else name
        infos.append(
            VariableInfo(
                name=name,
                path=ref.path,
                kind=ref.kind,
                dim=tuple(ref.dim),
                dtype=cast(DType, ref.dtype),
                unit=ref.unit,
                description=ref.description,
                start=ref.start,
                size=ref.size,
                has_default=ref.default_value is not None,
                manifold=cast(ManifoldType | None, ref.manifold),
                representation=cast(SO3Representation | None, ref.representation),
            )
        )
    return tuple(infos)


@dataclass(frozen=True)
class VariableSpaceDescription:
    """编译计划中一个扁平变量空间的布局摘要。"""

    kind: str
    """空间名称，例如 `x`、`u` 或 `p`。"""
    total_size: int
    """该空间的扁平标量总数。"""
    infos: tuple[VariableInfo, ...]
    """按存储顺序排列的变量元数据。"""


@dataclass(frozen=True)
class StatePairInfo:
    """同一状态路径的存储坐标与切空间导数元数据。"""

    storage: VariableInfo
    """保存在 `x` 空间中的状态表示。"""
    tangent: VariableInfo
    """保存在 `xdot` 空间中的导数表示。"""


@dataclass(frozen=True)
class ModelDescription:
    """从编译计划提取的路径、执行顺序、向量空间与状态配对信息。"""

    name: str
    """系统根名称。"""
    execution_order: tuple[str, ...]
    """运行时 Block 的拓扑执行顺序。"""
    spaces: Mapping[str, VariableSpaceDescription]
    """以空间名索引的变量布局描述。"""
    state_pairs: tuple[StatePairInfo, ...]
    """按完整路径匹配的状态存储与切空间配对。"""

    def __post_init__(self) -> None:
        """快照变量空间映射并提供只读视图，防止外部改写规范布局集合。"""
        object.__setattr__(self, "spaces", MappingProxyType(dict(self.spaces)))

    @classmethod
    def from_plan(cls, plan: PyCompiledPlan, *, name: str) -> ModelDescription:
        """从 Rust 编译计划构造公开模型描述。

        Args:
            plan: Rust 编译器生成的计划。
            name: 系统根名称。

        Returns:
            包含各向量空间布局和执行顺序的描述。
        """
        plans: dict[str, PyVariableSpacePlan | None] = {
            "x": plan.x_plan,
            "xdot": plan.xdot_plan,
            "xd": plan.xd_plan,
            "u": plan.u_plan,
            "p": plan.p_plan,
            "y": plan.y_plan,
            "effects": plan.effect_plan,
        }
        default_paths = {
            "x": set(plan.state_defaults),
            "xd": set(plan.discrete_state_defaults),
        }
        spaces: dict[str, VariableSpaceDescription] = {}
        for key, space_plan in plans.items():
            if space_plan is not None:
                infos = _variable_infos(space_plan.refs)
                if key in default_paths:
                    paths = default_paths[key]
                    infos = tuple(
                        replace(info, has_default=info.path in paths) for info in infos
                    )
                spaces[key] = VariableSpaceDescription(
                    kind=space_plan.kind,
                    total_size=space_plan.total_size,
                    infos=infos,
                )
        xd_infos = {info.path: info for info in spaces["xdot"].infos}
        state_pairs = tuple(
            StatePairInfo(storage=info, tangent=xd_infos[info.path])
            for info in spaces["x"].infos
            if info.path in xd_infos
        )
        return cls(
            name=name,
            execution_order=tuple(plan.execution_order),
            spaces=spaces,
            state_pairs=state_pairs,
        )


@dataclass(frozen=True)
class RemovedBranch:
    """没有到达任何执行入口保留根的内部计算。"""

    path: str
    """被移除计算的完整变量路径。"""
    reason: str
    """移除原因，不涉及代数或默认值推断。"""


@dataclass(frozen=True)
class EntryOptimization:
    """一个执行入口的表达式根数量。"""

    entry: str
    """连续、动力学、转移、约束或观测入口名称。"""
    total: int
    """未裁切时的表达式根数量。"""
    retained: int
    """依赖分析后保留的表达式根数量。"""


@dataclass(frozen=True)
class OptimizationReport:
    """编译策略和各入口依赖裁切结果。"""

    enabled: bool
    """是否启用 FlyRuler 依赖裁切。"""
    removed_branches: tuple[RemovedBranch, ...]
    """全部执行入口均不需要的计算；顺序按路径固定。"""
    entries: tuple[EntryOptimization, ...]
    """各生成入口的表达式根统计。"""


def _optimization_report(plan: PyCompiledPlan, *, enabled: bool) -> OptimizationReport:
    """按实际执行根汇总依赖裁切结果，区分保留计算与被移除的声明。"""
    roots: set[tuple[str, str, str]] = set()
    for path, program in plan.block_programs.items():
        for kind, names in (
            ("state_outputs", program.state_outputs),
            ("input_outputs", program.input_outputs),
            ("effects", program.effects),
        ):
            roots.update((path, kind, name) for name in names)
        for kind, values in (
            ("dynamics", program.dynamics_entries),
            ("next_step", program.next_step_entries),
            ("constraints", program.constraint_entries),
        ):
            roots.update((path, kind, value.name) for value in values)
    retained: set[tuple[str, str, str]] = set()
    entries: list[EntryOptimization] = []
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
        slices = (*slices, ("observe", plan.output_slice))
    for entry, execution in slices:
        selected = {
            (block.block_path, kind, name)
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
        }
        retained.update(selected)
        entries.append(
            EntryOptimization(
                entry,
                len(roots),
                len(selected) if enabled or entry == "observe" else len(roots),
            )
        )
    removed = (
        tuple(
            RemovedBranch(
                f"{path}::{name}", "未被动力学、更新、约束、顶层输出或 effects 依赖"
            )
            for path, _, name in sorted(roots - retained)
        )
        if enabled
        else ()
    )
    return OptimizationReport(enabled, removed, tuple(entries))
