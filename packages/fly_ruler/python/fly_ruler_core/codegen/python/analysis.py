"""同一 plan 的后端分析；只复用结构，不保存任何运行期值。"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from fly_ruler_core._core import PyCompiledPlan, PyExprNode, PyJacobianPlan
from fly_ruler_core.codegen.assets import AssetManifest
from fly_ruler_core.codegen.capabilities import (
    PythonBackendName,
    validate_backend_capabilities,
)
from fly_ruler_core.codegen.casadi.blocks import BlockCompilation
from fly_ruler_core.codegen.errors import BackendCapabilityError
from fly_ruler_core.codegen.expressions import PlanExpressions
from fly_ruler_core.codegen.matrices import MatrixAnalysis
from fly_ruler_core.codegen.python.expression_program import (
    ExpressionProgram,
    build_expression_program,
)
from fly_ruler_core.codegen.resources import (
    ResourceCatalog,
    ResourceMap,
    resource_map_from_plan,
)
from fly_ruler_core.model.operators import _CallRequirement, _requirements
from fly_ruler_core.model.payloads import AssetArrays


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
    operator_requirements: tuple[_CallRequirement, ...] | None = None,
    assets: AssetArrays | None = None,
) -> _PythonPlanAnalysis:
    """Analyze plan structure, optionally using already-bound operator declarations.

    None resolves the current generation providers as usual. A supplied tuple is
    for consumers of an existing lowered graph; generation callers still validate
    providers if they rebuild that graph.
    """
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

    resources = ResourceCatalog(resource_map, assets=assets)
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
        AssetManifest.from_plan(
            plan, expressions=expressions, resources=resource_map, assets=assets
        ),
        matrices,
        jacobian_plans,
        _requirements(plan._operator_calls_json(prune_unused=prune_unused), backend)
        if operator_requirements is None
        else operator_requirements,
    )
