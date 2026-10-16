"""在现有局部 SSA 上选择 Block 表示并构造最小依赖的函数边界。"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from math import prod
from typing import Literal

from ..._core import PyExprNode
from ...casadi_options import CasadiOptions
from ..errors import BackendCapabilityError
from ..python.expression_program import ExpressionProgram

_BUDGET = 1024
_PROTECTED = frozenset(
    {
        "matmul",
        "solve",
        "inv",
        "sparse_matvec",
        "resource_call",
        "scan",
        "fold",
        "loop",
        "integrate",
        "system_jacobian",
    }
)
_INDEXING = frozenset(
    {
        "const",
        "time",
        "getitem",
        "transpose",
        "reshape",
        "squeeze",
        "unsqueeze",
        "expand_dims",
        "vector",
        "matrix",
        "scalar",
        "flatten",
        "concatenate",
        "stack",
        "zeros",
        "ones",
        "eye",
    }
)
_ELEMENTWISE = frozenset(
    {
        "add",
        "sub",
        "mul",
        "truediv",
        "neg",
        "pow",
        "sin",
        "cos",
        "tan",
        "asin",
        "acos",
        "asinh",
        "acosh",
        "atanh",
        "atan",
        "atan2",
        "sinh",
        "cosh",
        "tanh",
        "exp",
        "log",
        "log10",
        "sqrt",
        "abs",
        "sign",
        "floor",
        "ceil",
        "round",
        "maximum",
        "minimum",
        "greater_than",
        "less_than",
        "greater_equal",
        "less_equal",
        "equal",
        "not_equal",
        "logical_and",
        "logical_or",
        "logical_not",
        "where",
        "clip",
        "hadamard",
        "zeros_like",
        "ones_like",
        "radians",
        "degrees",
    }
)
# 没有 SX 能力声明的回调不能因显式 sx 而偷偷回退。
_SX_UNSUPPORTED = frozenset({"call", "get_at", "system_jacobian"})


@dataclass(frozen=True)
class BlockDecision:
    path: str
    mode: Literal["mx", "sx"]
    source: str
    reason: str
    cost: int | None
    pruned: bool = False

    def details(self) -> dict[str, str | int | float | bool]:
        return {
            "path": self.path,
            "mode": self.mode,
            "source": self.source,
            "reason": self.reason,
            "cost": -1 if self.cost is None else self.cost,
            "budget": _BUDGET,
            "pruned": self.pruned,
        }


def choose_block(
    path: str,
    programs: Sequence[ExpressionProgram],
    options: CasadiOptions,
) -> BlockDecision:
    """各阶段内部先 CSE，再累加实际阶段的预计标量工作量。"""
    operations = {
        binding.operation for program in programs for binding in program.bindings
    }
    forced = options.overrides.get(path)
    source = "override" if forced is not None else "default"
    if forced is None and options.block_mode != "auto":
        forced = options.block_mode
    unsupported = operations & _SX_UNSUPPORTED
    if forced == "sx" and unsupported:
        operation = sorted(unsupported)[0]
        raise BackendCapabilityError(
            backend="casadi",
            operation=operation,
            path=path,
            reason=(
                "explicit SX Block mode requires a declared "
                "SX-generatable implementation"
            ),
        )
    cost = 0
    unknown = False
    for program in programs:
        for binding in program.bindings:
            op, size = binding.operation, prod(binding.shape)
            if op in _INDEXING:
                continue
            if op in _ELEMENTWISE:
                cost += size * (2 if op == "clip" else 1)
            elif op == "matmul":
                arguments = binding.node.args or []
                left = node_shape(arguments[0]) if arguments else ()
                if left:
                    cost += size * max(0, 2 * left[-1] - 1)
                else:
                    unknown = True
            elif op in {"sum", "mean", "prod", "max_reduce", "min_reduce"}:
                args = binding.node.args or []
                count = prod(node_shape(args[0])) if args else 0
                cost += max(0, count - size) + (size if op == "mean" else 0)
            else:
                unknown = True
    estimate = None if unknown else cost
    if forced is not None:
        return BlockDecision(path, forced, source, "explicit representation", estimate)
    protected = operations & _PROTECTED
    if protected:
        return BlockDecision(
            path, "mx", "auto", "protected: " + ", ".join(sorted(protected)), estimate
        )
    if unknown:
        return BlockDecision(
            path, "mx", "auto", "unknown scalar cost or SX capability", None
        )
    return BlockDecision(
        path,
        "sx" if cost <= _BUDGET else "mx",
        "auto",
        "within scalar budget" if cost <= _BUDGET else "scalar budget exceeded",
        cost,
    )


def node_shape(node: PyExprNode) -> tuple[int, ...]:
    return tuple((node.dim if node.kind == "signal" else node.shape) or ())


def phase_context(
    roots: Sequence[tuple[str, PyExprNode]],
    var_env: Mapping[str, str],
) -> dict[str, object]:
    """只把本阶段真实读取的符号作为参数，不拼接整个 p。"""
    dependencies: dict[str, tuple[str, tuple[int, ...]]] = {}
    visited: set[tuple[str, str]] = set()

    def visit(node: PyExprNode) -> None:
        if node.expr_id is not None:
            if (node.kind, node.expr_id) in visited:
                return
            visited.add((node.kind, node.expr_id))
        if node.kind == "signal":
            key = node.path if node.path in var_env else node.name
            if key in var_env:
                assert key is not None
                dependencies[var_env[key]] = (key, node_shape(node))
                return
            if node.expr is not None:
                visit(node.expr)
            return
        if node.op == "time":
            dependencies["t"] = ("t", ())
        for child in [
            *(node.args or []),
            *(node.kwargs or {}).values(),
            *(node.items or []),
        ]:
            visit(child)

    for _, root in roots:
        visit(root)
    args: list[dict[str, object]] = []
    symbols: dict[str, str] = {}
    for index, (access, (_, shape)) in enumerate(sorted(dependencies.items())):
        flat = f"_a{index}"
        logical = _reshape(flat, shape)
        symbols[access] = logical
        args.append({"symbol": flat, "size": prod(shape), "access": access})
    return {
        "arguments": args,
        "bindings": [
            {"access": "_" + access, "value": value}
            for access, value in symbols.items()
        ],
        "results": [
            {"target": name, "reshape": _reshape(f"_values[{i}]", node_shape(node))}
            for i, (name, node) in enumerate(roots)
        ],
    }


def _reshape(flat: str, shape: tuple[int, ...]) -> str:
    if len(shape) <= 1:
        return flat
    return f"ca.reshape({flat}, {shape[1]}, {shape[0]}).T"


__all__: list[str] = []
