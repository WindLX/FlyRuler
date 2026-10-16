"""同一 plan 的后端分析；只复用结构，不保存任何运行期值。"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from ..._core import PyCompiledPlan, PyExprNode, PyJacobianPlan
from ...ops import _CallRequirement, _requirements
from ..assets import AssetManifest
from ..capabilities import PythonBackendName, validate_backend_capabilities
from ..casadi.blocks import BlockCompilation
from ..errors import BackendCapabilityError
from ..expressions import PlanExpressions
from ..matrices import MatrixAnalysis
from ..program import ResourceMap
from ..resources import ResourceCatalog, resource_map_from_plan
from .expression_program import ExpressionProgram, build_expression_program


@dataclass
class _PythonPlanAnalysis:
    plan: PyCompiledPlan
    backend: PythonBackendName
    prune_unused: bool
    expressions: PlanExpressions
    operations: frozenset[str]
    resources: ResourceCatalog
    assets: AssetManifest
    matrices: MatrixAnalysis
    jacobian_plans: list[PyJacobianPlan]
    operator_requirements: tuple[_CallRequirement, ...] = ()
    casadi: BlockCompilation | None = None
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
    expressions = PlanExpressions(plan, prune_unused=prune_unused)
    jacobian_plans = list(expressions.jacobian_plans)

    resource_map = (
        resource_map_from_plan(plan) if resource_map is None else dict(resource_map)
    )
    if prune_unused:
        resource_map = {
            path: data
            for path, data in resource_map.items()
            if path in expressions.resource_paths
        }

    resources = ResourceCatalog(resource_map)
    matrices = MatrixAnalysis(resources, expressions)
    operations = validate_backend_capabilities(
        plan, backend, expressions=expressions, matrices=matrices
    )

    if jacobian_plans and backend == "numpy":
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

    return _PythonPlanAnalysis(
        plan,
        backend,
        prune_unused,
        expressions,
        operations,
        resources,
        AssetManifest.from_plan(plan, expressions=expressions, resources=resource_map),
        matrices,
        jacobian_plans,
        _requirements(plan._operator_calls_json(prune_unused=prune_unused), backend),
    )
