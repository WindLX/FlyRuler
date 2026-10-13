"""生成 NumPy、CasADi、JAX 与 Torch 代码时各算子的能力声明。

元数据推断回答表达式在结构上是否有意义，本模块回答的是另一个问题：某个数值
后端能否保持它的值与导数语义。校验发生在渲染源码之前，因此不支持的算子会带上
模型路径被报出，而不是稍后变成缺失的 `np.*` 或 `ca.*` 属性。
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Literal

from .._core import PyCompiledPlan, PyExecutionSlice, PyExprNode, PyJacobianPlan
from .errors import BackendCapabilityError

type PythonBackendName = Literal["numpy", "casadi", "jax", "torch"]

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
        "ceil",
        "clip",
        "concatenate",
        "const",
        "cos",
        "cosh",
        "cross",
        "custom_call",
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
    "numpy": {
        "custom_call": "Python function objects cannot be persisted in SystemIR",
    },
    "jax": {
        "custom_call": "Python function objects cannot be persisted in SystemIR",
    },
    "torch": {
        "custom_call": "Python function objects cannot be persisted in SystemIR",
    },
    "casadi": {
        "custom_call": "Python function objects cannot be persisted in SystemIR",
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
    slices: Sequence[PyExecutionSlice] | None = None,
    jacobian_plans: Sequence[PyJacobianPlan] = (),
) -> frozenset[str]:
    """在生成后端源码前校验计划中持久化的全部表达式。

    Args:
        plan: 已编译的模型计划，遍历其中每个 block 的状态输出、输入输出、
            动力学、下一步、约束与 effect 表达式。
        backend: 目标后端名，可选 `"numpy"`、`"casadi"`、`"jax"` 或 `"torch"`。
        slices: 指定时仅校验这些活执行根；None 表示校验完整计划。
        jacobian_plans: 实际保留的雅可比查询。

    Returns:
        计划中实际出现且通过校验的算子名集合。

    Raises:
        ValueError: 某个表达式节点没有算子名。
        BackendCapabilityError: 算子缺少能力声明、被该后端标记为不支持，
            或 CasADi 的 norm、max_reduce、min_reduce 使用了不支持的参数形式。
    """

    operations: set[str] = set()
    visited: set[tuple[str, str]] = set()

    def visit(node: PyExprNode, path: str) -> None:
        kind = node.kind
        expr_id = node.expr_id
        if expr_id is not None:
            key = (kind, expr_id)
            if key in visited:
                return
            visited.add(key)
        if kind != "expr":
            if node.expr is not None:
                visit(node.expr, path)
            for item in node.items or []:
                visit(item, path)
            return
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
        for arg in node.args or []:
            visit(arg, path)
        for argument in (node.kwargs or {}).values():
            visit(argument, path)

    selected: dict[str, dict[str, set[str]]] = {}
    if slices is not None:
        for execution_slice in slices:
            for block_slice in execution_slice.blocks:
                root_sets = selected.setdefault(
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
                root_sets["state_outputs"].update(block_slice.state_outputs)
                root_sets["input_outputs"].update(block_slice.input_outputs)
                root_sets["dynamics"].update(block_slice.dynamics)
                root_sets["next_step"].update(block_slice.next_step)
                root_sets["constraints"].update(block_slice.constraints)
                root_sets["effects"].update(block_slice.effects)

    for block in plan.block_programs.values():
        visited.clear()
        selected_roots = selected.get(block.path)
        if slices is not None and selected_roots is None:
            continue
        state_outputs = list(block.state_outputs.items())
        input_outputs = list(block.input_outputs.items())
        dynamics = list(block.dynamics_entries)
        next_step = list(block.next_step_entries)
        constraints = list(block.constraint_entries)
        effects = list(block.effects.items())
        if selected_roots is not None:
            state_outputs = [
                (name, expression)
                for name, expression in state_outputs
                if name in selected_roots["state_outputs"]
            ]
            input_outputs = [
                (name, expression)
                for name, expression in input_outputs
                if name in selected_roots["input_outputs"]
            ]
            dynamics = [
                entry for entry in dynamics if entry.name in selected_roots["dynamics"]
            ]
            next_step = [
                entry
                for entry in next_step
                if entry.name in selected_roots["next_step"]
            ]
            constraints = [
                entry
                for entry in constraints
                if entry.name in selected_roots["constraints"]
            ]
            effects = [
                (name, expression)
                for name, expression in effects
                if name in selected_roots["effects"]
            ]
        for name, expression in state_outputs:
            visit(expression, f"{block.path}::{name}")
        for name, expression in input_outputs:
            visit(expression, f"{block.path}::{name}")
        for entry in dynamics:
            visit(entry.expr, entry.path)
        for entry in next_step:
            visit(entry.expr, entry.path)
        for entry in constraints:
            visit(entry.expr, entry.path)
        for name, expression in effects:
            visit(expression, f"{block.path}::{name}")
    for query in jacobian_plans:
        visited.clear()
        visit(query.expression, query.block_path)
    return frozenset(operations)
