"""Explicit operation capabilities for generated NumPy, CasADi and JAX code.

Metadata inference answers whether an expression is structurally meaningful.
This module answers the separate question of whether a particular numerical
backend can preserve its value and derivative semantics. Validation happens
before source rendering, so an unsupported operation is reported with its
model path instead of becoming a missing ``np.*``/``ca.*`` attribute later.
"""

from __future__ import annotations

from typing import Literal

from .._core import PyCompiledPlan, PyExprNode
from .errors import BackendCapabilityError

type PythonBackendName = Literal["numpy", "casadi", "jax"]

# This list is intentionally repeated rather than derived as "all registered
# operations minus unsupported". Adding a Rust operation without deciding its
# backend semantics must fail codegen until this matrix is reviewed.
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
    plan: PyCompiledPlan, backend: PythonBackendName
) -> frozenset[str]:
    """Validate every persisted expression before emitting backend source."""

    operations: set[str] = set()

    def visit(node: PyExprNode, path: str) -> None:
        if node.kind != "expr":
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

    for block in plan.block_programs.values():
        for name, expression in block.state_outputs.items():
            visit(expression, f"{block.path}::{name}")
        for name, expression in block.input_outputs.items():
            visit(expression, f"{block.path}::{name}")
        for entry in block.dynamics_entries:
            visit(entry.expr, entry.path)
        for entry in block.next_step_entries:
            visit(entry.expr, entry.path)
        for entry in block.constraint_entries:
            visit(entry.expr, entry.path)
        for name, expression in block.effects.items():
            visit(expression, f"{block.path}::{name}")
    return frozenset(operations)
