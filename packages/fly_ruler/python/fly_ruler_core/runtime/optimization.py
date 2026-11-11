"""依赖裁切的只读报告；统计表达式根，不代表后端指令数。"""

from dataclasses import dataclass

from fly_ruler_core._core import PyCompiledPlan, PyExecutionSlice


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


def optimization_report(plan: PyCompiledPlan, *, enabled: bool) -> OptimizationReport:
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
