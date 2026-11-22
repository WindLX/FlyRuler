"""同一 plan 的后端分析；只复用结构，不保存任何运行期值。"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field

from fly_ruler_core._core import PyCompiledPlan, PyExprNode, PyJacobianPlan
from fly_ruler_core.codegen.assets import _AssetManifest
from fly_ruler_core.codegen.capabilities import (
    _PythonBackendName,
    _validate_backend_capabilities,
)
from fly_ruler_core.codegen.casadi.blocks import _BlockCompilation
from fly_ruler_core.codegen.errors import BackendCapabilityError
from fly_ruler_core.codegen.expressions import _PlanExpressions
from fly_ruler_core.codegen.matrices import _MatrixAnalysis
from fly_ruler_core.codegen.resources import (
    ResourceMap,
    _resource_map_from_plan,
    _ResourceCatalog,
)
from fly_ruler_core.model.assets import AssetArrays
from fly_ruler_core.operators._requirements import OperatorRequirement, _operator_inputs

from .expression_program import _build_expression_program, _ExpressionProgram


@dataclass
class _PythonPlanAnalysis:
    """一次目标生成共享的活根、能力、资源、资产、矩阵与 SSA 分析，不属于运行实例。"""

    plan: PyCompiledPlan
    backend: _PythonBackendName
    prune_unused: bool
    expressions: _PlanExpressions
    operations: frozenset[str]
    resources: _ResourceCatalog
    assets: _AssetManifest
    matrices: _MatrixAnalysis
    jacobian_plans: list[PyJacobianPlan]
    operator_requirements: tuple[OperatorRequirement, ...] = ()
    casadi: _BlockCompilation | None = None
    programs: dict[tuple[str, str, str], _ExpressionProgram] = field(
        default_factory=dict
    )

    def expression_program(
        self, key: tuple[str, str, str], roots: Sequence[tuple[str, PyExprNode]]
    ) -> _ExpressionProgram:
        """按 Block、阶段与变体键复用本次生成的表达式程序，不建立跨模型全局缓存。"""
        program = self.programs.get(key)
        if program is None:
            program = _build_expression_program(roots)
            self.programs[key] = program
        return program


def _analyze_plan(
    plan: PyCompiledPlan,
    backend: _PythonBackendName,
    resource_map: ResourceMap | None = None,
    *,
    prune_unused: bool = True,
    operator_requirements: tuple[OperatorRequirement, ...] | None = None,
    assets: AssetArrays | None = None,
) -> _PythonPlanAnalysis:
    """分析计划结构；复用已有图时可显式传入保存的算子要求。

    None 表示按正常生成流程解析当前提供者。显式元组用于消费已有闭合图；
    实际重建该图的生成调用者仍须验证提供者，不借保存快照跳过检查。
    """
    expressions = _PlanExpressions(plan, prune_unused=prune_unused)
    jacobian_plans = list(expressions.jacobian_plans)

    resource_map = (
        _resource_map_from_plan(plan) if resource_map is None else dict(resource_map)
    )
    if prune_unused:
        resource_map = {
            path: data
            for path, data in resource_map.items()
            if path in expressions.resource_paths
        }

    resources = _ResourceCatalog(resource_map, assets=assets)
    matrices = _MatrixAnalysis(resources, expressions)
    operations = _validate_backend_capabilities(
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
        _AssetManifest.from_plan(
            plan, expressions=expressions, resources=resource_map, assets=assets
        ),
        matrices,
        jacobian_plans,
        _operator_inputs(plan._operator_calls_json(prune_unused=prune_unused), backend)[
            0
        ]
        if operator_requirements is None
        else operator_requirements,
    )
