"""生成 NumPy、CasADi 与 JAX 代码时各算子的能力声明。

元数据推断回答表达式在结构上是否有意义，本模块回答的是另一个问题：某个数值
后端能否保持它的值与导数语义。校验发生在渲染源码之前，因此不支持的算子会带上
模型路径被报出，而不是稍后变成缺失的 `np.*` 或 `ca.*` 属性。
"""

from __future__ import annotations

from typing import Literal

from fly_ruler_core._core import PyCompiledPlan
from fly_ruler_core.codegen.errors import BackendCapabilityError
from fly_ruler_core.codegen.expressions import PlanExpressions
from fly_ruler_core.codegen.matrices import MatrixAnalysis, matrix_view
from fly_ruler_core.codegen.resources import ResourceCatalog, resource_map_from_plan

type PythonBackendName = Literal["numpy", "casadi", "jax"]

# 这份列表刻意逐项重复书写，而不是由「全部已注册运算
# 减去不支持的运算」推导得出。新增 Rust 运算却未确定其后端
# 语义时，codegen 必须失败，直到这张矩阵得到复核。
_DECLARED_OPERATIONS = frozenset(
    {
        "abs",
        "acos",
        "acosh",
        "add",
        "add_at",
        "argmax",
        "argmin",
        "asin",
        "asinh",
        "atan",
        "atan2",
        "atanh",
        "call",
        "ceil",
        "clip",
        "concatenate",
        "const",
        "cos",
        "cosh",
        "cross",
        "degrees",
        "det",
        "dot",
        "exp",
        "expand_dims",
        "eye",
        "flatten",
        "floor",
        "get_at",
        "getitem",
        "greater_equal",
        "greater_than",
        "hadamard",
        "if_else",
        "inv",
        "less_equal",
        "less_than",
        "log",
        "log10",
        "logic_and",
        "logic_not",
        "logic_or",
        "matmul",
        "matrix",
        "max",
        "max_reduce",
        "mean",
        "min",
        "min_reduce",
        "mul",
        "neg",
        "norm",
        "ones",
        "ones_like",
        "polyval",
        "pow",
        "power",
        "prod",
        "radians",
        "regularized_divide",
        "reshape",
        "resource_call",
        "round",
        "scalar",
        "sign",
        "sin",
        "sinh",
        "smooth_abs",
        "smooth_clip",
        "smooth_norm",
        "smooth_positive",
        "smooth_sqrt",
        "solve",
        "sqrt",
        "squeeze",
        "stack",
        "ste",
        "stop_gradient",
        "sub",
        "sum",
        "tan",
        "tanh",
        "time",
        "transpose",
        "truediv",
        "unsqueeze",
        "update_at",
        "vector",
        "where",
        "zeros",
        "zeros_like",
    }
)

_UNSUPPORTED: dict[PythonBackendName, dict[str, str]] = {
    "numpy": {},
    "jax": {},
    "casadi": {
        "argmax": "CasADi SX has no argmax operation with NumPy semantics",
        "argmin": "CasADi SX has no argmin operation with NumPy semantics",
        "stop_gradient": "CasADi stop_diff is unavailable for SX expressions",
        "ste": (
            "a straight-through estimator requires backend-specific custom derivatives"
        ),
        "update_at": "CasADi SX does not provide functional indexed update semantics",
        "add_at": "CasADi SX does not provide functional indexed scatter-add semantics",
        "round": "CasADi does not implement NumPy banker-rounding semantics",
    },
}


def validate_backend_capabilities(
    plan: PyCompiledPlan,
    backend: PythonBackendName,
    *,
    expressions: PlanExpressions | None = None,
    matrices: MatrixAnalysis | None = None,
) -> frozenset[str]:
    """校验共同活根视图中的操作；直接调用时检查完整计划。"""
    if expressions is None:
        expressions = PlanExpressions(plan, prune_unused=False)
    if matrices is None:
        resources = ResourceCatalog(
            {
                path: data
                for path, data in resource_map_from_plan(plan).items()
                if path in expressions.resource_paths
            }
        )
        matrices = MatrixAnalysis(resources, expressions)
    operations: set[str] = set()
    for node, path in expressions.operations:
        operation = node.op
        if operation is None:
            raise ValueError(f"Expression at {path} is missing its operation name")
        if operation not in _DECLARED_OPERATIONS:
            raise BackendCapabilityError(
                backend=backend,
                operation=operation,
                path=path,
                reason="operation has no reviewed backend capability declaration",
            )
        args = node.args or []
        sparse_inputs = [
            (index, matrix_view(arg, matrices.sparse_shapes, matrices.views))
            for index, arg in enumerate(args)
        ]
        for index, view in sparse_inputs:
            if view is not None and (
                operation not in {"transpose", "matmul"}
                or operation == "matmul"
                and index != 0
            ):
                raise BackendCapabilityError(
                    backend=backend,
                    operation=operation,
                    path=path,
                    reason=(
                        f"sparse matrix {view.shape}: transpose/left matmul supported; "
                        "explicitly observe a dense matrix for other operations"
                    ),
                )
        operations.add(operation)
        reason = _UNSUPPORTED[backend].get(operation)
        if reason is not None:
            raise BackendCapabilityError(
                backend=backend,
                operation=operation,
                path=path,
                reason=reason,
            )
        if backend == "casadi" and operation == "norm":
            ord_node = (node.kwargs or {}).get("ord")
            order = 2 if ord_node is None else ord_node.value
            if order not in (1, 2, "fro", "frobenius"):
                raise BackendCapabilityError(
                    backend=backend,
                    operation=operation,
                    path=path,
                    reason=(
                        "CasADi norm supports ord=1, ord=2 and Frobenius, "
                        f"got {order!r}"
                    ),
                )
        if backend == "casadi" and operation in {"max_reduce", "min_reduce"}:
            axis_node = (node.kwargs or {}).get("axis")
            if axis_node is not None and axis_node.value is not None:
                raise BackendCapabilityError(
                    backend=backend,
                    operation=operation,
                    path=path,
                    reason="CasADi mmax/mmin only support a global reduction",
                )
    return frozenset(operations)
