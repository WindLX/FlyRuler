"""按 Rust 执行切片建立共同活根视图，不重做调度或展开共享 DAG。"""

from __future__ import annotations

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from fly_ruler_core._core import (
    PyBlockExecutionSlice,
    PyCompiledPlan,
    PyExecutionSlice,
    PyExprNode,
    PyJacobianPlan,
)


@dataclass(frozen=True)
class _ExpressionRoot:
    """一个阶段结果的表达式根，保存目标标签、Block 完整路径与 Rust 节点。"""

    target: str
    path: str
    node: PyExprNode


@dataclass(frozen=True)
class _BlockExpressions:
    """按状态输出、输入输出、动力学、转移、约束和效应分组的有序 Block 活根。"""

    state_outputs: tuple[_ExpressionRoot, ...]
    input_outputs: tuple[_ExpressionRoot, ...]
    dynamics: tuple[_ExpressionRoot, ...]
    next_step: tuple[_ExpressionRoot, ...]
    constraints: tuple[_ExpressionRoot, ...]
    effects: tuple[_ExpressionRoot, ...]

    @property
    def phase1(self) -> tuple[_ExpressionRoot, ...]:
        """返回可在状态阶段求值的根，不混入依赖当前输入的计算。"""
        return self.state_outputs

    @property
    def phase2(self) -> tuple[_ExpressionRoot, ...]:
        """按公开阶段次序合并输入相关输出、动力学、约束、转移和效应根。"""
        return (
            *self.input_outputs,
            *self.dynamics,
            *self.constraints,
            *self.next_step,
            *self.effects,
        )

    def select(self, slices: Sequence[PyBlockExecutionSlice]) -> _BlockExpressions:
        """按执行切片保留目标名匹配的根，保持原分组与顺序。"""
        return _BlockExpressions(
            *(
                tuple(
                    root
                    for root in roots
                    if root.target.removeprefix("_constrain::") in names
                )
                for roots, names in (
                    (self.state_outputs, {n for s in slices for n in s.state_outputs}),
                    (self.input_outputs, {n for s in slices for n in s.input_outputs}),
                    (self.dynamics, {n for s in slices for n in s.dynamics}),
                    (self.next_step, {n for s in slices for n in s.next_step}),
                    (self.constraints, {n for s in slices for n in s.constraints}),
                    (self.effects, {n for s in slices for n in s.effects}),
                )
            )
        )


class _PlanExpressions:
    """能力检查、资源扫描与阶段 SSA 共用的表达式事实。"""

    def __init__(self, plan: PyCompiledPlan, *, prune_unused: bool) -> None:
        """从 Rust 计划和裁切策略固定活根及阶段变体，供能力、资源和 SSA 共用。"""
        self.plan = plan
        self.prune_unused = prune_unused
        self.blocks = {
            path: _BlockExpressions(
                tuple(
                    _ExpressionRoot(n, f"{path}::{n}", v)
                    for n, v in sorted(b.state_outputs.items())
                ),
                tuple(
                    _ExpressionRoot(n, f"{path}::{n}", v)
                    for n, v in sorted(b.input_outputs.items())
                ),
                tuple(
                    _ExpressionRoot(e.name, e.path, e.expr) for e in b.dynamics_entries
                ),
                tuple(
                    _ExpressionRoot(e.name, e.path, e.expr) for e in b.next_step_entries
                ),
                tuple(
                    _ExpressionRoot(f"_constrain::{e.name}", e.path, e.expr)
                    for e in b.constraint_entries
                ),
                tuple(
                    _ExpressionRoot(n, f"{path}::{n}", v)
                    for n, v in sorted(b.effects.items())
                ),
            )
            for path, b in plan.block_programs.items()
        }
        self.live = (
            self.select((plan.continuous_slice, plan.constraint_slice))
            if prune_unused
            else self.blocks
        )
        query_paths = {
            b.block_path
            for s in (plan.continuous_slice, plan.constraint_slice)
            for b in s.blocks
            if "value" in b.input_outputs
        }
        self.jacobian_plans: tuple[PyJacobianPlan, ...] = tuple(
            q
            for q in plan.jacobian_plans
            if not prune_unused or q.block_path in query_paths
        )
        self._variants: dict[str, list[tuple[str, _BlockExpressions]]] = {}
        for suffix, slices in (
            ("", (plan.continuous_slice,)),
            ("_dynamics", (plan.dynamics_slice,)),
            ("_constraint", (plan.constraint_slice,)),
            ("_start", (plan.start_transition_slice,)),
            ("_final", (plan.end_transition_slice, plan.observation_slice)),
            ("_observe", (plan.output_slice,)),
        ):
            if (
                suffix
                and not prune_unused
                and suffix not in ("_start", "_final", "_observe")
            ):
                continue
            selected = (
                self.blocks if not suffix and not prune_unused else self.select(slices)
            )
            for path, block in selected.items():
                self._variants.setdefault(path, []).append((suffix, block))
        operations = []
        resources: set[str] = set()
        for node, path in self.walk():
            if node.kind == "expr":
                operations.append((node, path))
            elif node.kind == "resource" and node.path is not None:
                resources.add(node.path)
        self.operations = tuple(operations)
        self.resource_paths = frozenset(resources)

    def select(
        self, slices: Sequence[PyExecutionSlice]
    ) -> dict[str, _BlockExpressions]:
        """归并各执行切片的 Block 选择，交付按 Block 路径索引的保留根。"""
        selected: dict[str, list[PyBlockExecutionSlice]] = {}
        for execution_slice in slices:
            for block in execution_slice.blocks:
                selected.setdefault(block.block_path, []).append(block)
        return {
            path: self.blocks[path].select(parts)
            for path, parts in selected.items()
            if path in self.blocks
        }

    def variants(self, path: str) -> Iterator[tuple[str, _BlockExpressions]]:
        """按既定顺序产出指定 Block 的阶段变体；没有变体时产出空序列。"""
        yield from self._variants.get(path, ())

    def walk(self) -> Iterator[tuple[PyExprNode, str]]:
        """按作用域内节点身份去重遍历活根及 Jacobian 表达式，不递归展开共享 DAG。"""
        scopes = [tuple((*b.phase1, *b.phase2)) for b in self.live.values()]
        scopes.extend(
            (_ExpressionRoot("value", q.block_path, q.expression),)
            for q in self.jacobian_plans
        )
        for roots in scopes:
            seen: set[tuple[str, str]] = set()
            for root in roots:
                pending = [root.node]
                while pending:
                    node = pending.pop()
                    if node.expr_id is not None:
                        key = (node.kind, node.expr_id)
                        if key in seen:
                            continue
                        seen.add(key)
                    yield node, root.path
                    children = [
                        *(node.args or []),
                        *(node.kwargs or {}).values(),
                        *(node.items or []),
                    ]
                    if node.expr is not None:
                        children.insert(0, node.expr)
                    pending.extend(reversed(children))
