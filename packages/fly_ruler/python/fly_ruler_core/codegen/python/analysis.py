"""同一 plan 的后端分析；只复用结构，不保存任何运行期值。"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from ..._core import PyCompiledPlan, PyExprNode, PyJacobianPlan
from ...casadi_options import CasadiOptions
from ...ops import _requirements
from ..capabilities import PythonBackendName, validate_backend_capabilities
from ..casadi.blocks import BlockDecision
from ..program import ResourceMap
from ..resources import resource_map_from_plan
from .expression_program import ExpressionProgram, build_expression_program


@dataclass
class _PythonPlanAnalysis:
    plan: PyCompiledPlan
    backend: PythonBackendName
    prune_unused: bool
    operations: frozenset[str]
    resource_map: ResourceMap
    jacobian_plans: list[PyJacobianPlan]
    operator_requirements: tuple[dict[str, object], ...] = ()
    casadi_options: CasadiOptions | None = None
    casadi_blocks: dict[str, BlockDecision] = field(default_factory=dict)
    programs: dict[tuple[str, str, str], ExpressionProgram] = field(
        default_factory=dict
    )

    def expression_program(
        self, key: tuple[str, str, str], roots: Sequence[tuple[str, PyExprNode]]
    ) -> ExpressionProgram:
        program = self.programs.get(key)
        if program is None:
            program = build_expression_program(roots)
            self.programs[key] = program
        return program


def analyze_plan(
    plan: PyCompiledPlan,
    backend: PythonBackendName,
    resource_map: ResourceMap | None = None,
    *,
    prune_unused: bool = True,
) -> _PythonPlanAnalysis:
    jacobian_plans = list(plan.jacobian_plans)
    selected_query_paths = {
        block.block_path
        for block in (
            *plan.continuous_slice.blocks,
            *plan.constraint_slice.blocks,
        )
        if "value" in block.input_outputs
    }
    if prune_unused:
        jacobian_plans = [
            query
            for query in jacobian_plans
            if query.block_path in selected_query_paths
        ]
    operations = validate_backend_capabilities(
        plan,
        backend,
        (
            (
                plan.continuous_slice,
                plan.constraint_slice,
            )
            if prune_unused
            else None
        ),
        jacobian_plans,
    )
    if jacobian_plans and backend == "numpy":
        from ..errors import BackendCapabilityError

        query = jacobian_plans[0]
        raise BackendCapabilityError(
            backend="numpy",
            operation="system_jacobian",
            path=query.block_path,
            reason=(
                "system-level Jacobians require automatic differentiation; "
                "compile with the CasADi or JAX backend"
            ),
        )

    resource_map = (
        resource_map_from_plan(plan) if resource_map is None else dict(resource_map)
    )
    if prune_unused:
        selected_roots: dict[str, dict[str, set[str]]] = {}
        for execution_slice in (plan.continuous_slice, plan.constraint_slice):
            for block_slice in execution_slice.blocks:
                roots = selected_roots.setdefault(
                    block_slice.block_path,
                    {
                        key: set()
                        for key in (
                            "state_outputs",
                            "input_outputs",
                            "dynamics",
                            "next_step",
                            "constraints",
                            "effects",
                        )
                    },
                )
                roots["state_outputs"].update(block_slice.state_outputs)
                roots["input_outputs"].update(block_slice.input_outputs)
                roots["dynamics"].update(block_slice.dynamics)
                roots["next_step"].update(block_slice.next_step)
                roots["constraints"].update(block_slice.constraints)
                roots["effects"].update(block_slice.effects)
        resource_paths: set[str] = set()
        visited_resources: set[tuple[str, str]] = set()

        def collect_resource_paths(node: PyExprNode) -> None:
            kind = node.kind
            expr_id = node.expr_id
            if expr_id is not None:
                key = (kind, expr_id)
                if key in visited_resources:
                    return
                visited_resources.add(key)
            if kind == "resource" and node.path is not None:
                resource_paths.add(node.path)
            if node.expr is not None:
                collect_resource_paths(node.expr)
            for child in node.args or []:
                collect_resource_paths(child)
            for child in (node.kwargs or {}).values():
                collect_resource_paths(child)
            for child in node.items or []:
                collect_resource_paths(child)

        for block_path, roots in selected_roots.items():
            visited_resources.clear()
            block_program = plan.block_program(block_path)
            if block_program is None:
                continue
            for name in roots["state_outputs"]:
                collect_resource_paths(block_program.state_outputs[name])
            for name in roots["input_outputs"]:
                collect_resource_paths(block_program.input_outputs[name])
            for entry in block_program.dynamics_entries:
                if entry.name in roots["dynamics"]:
                    collect_resource_paths(entry.expr)
            for entry in block_program.next_step_entries:
                if entry.name in roots["next_step"]:
                    collect_resource_paths(entry.expr)
            for entry in block_program.constraint_entries:
                if entry.name in roots["constraints"]:
                    collect_resource_paths(entry.expr)
            for name in roots["effects"]:
                collect_resource_paths(block_program.effects[name])
        for query in jacobian_plans:
            visited_resources.clear()
            collect_resource_paths(query.expression)
        resource_map = {
            path: data for path, data in resource_map.items() if path in resource_paths
        }

    return _PythonPlanAnalysis(
        plan,
        backend,
        prune_unused,
        operations,
        resource_map,
        jacobian_plans,
        _requirements(plan._operator_calls_json(prune_unused=prune_unused), backend),
    )
