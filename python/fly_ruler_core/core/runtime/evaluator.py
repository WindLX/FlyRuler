"""Runtime evaluator for Signal-first IR.

Evaluates typed PyExprNode trees with a concrete MathBackend.
Only works with Rust-backed PyExprNode and PyBlockProgram objects —
no dict fallback.
"""

from __future__ import annotations

import numbers
from dataclasses import dataclass, field
from typing import Any, Type

from ..._core import PyBlockProgram, PyExprNode, get_op_spec
from .backend import MathBackend
from .types import SymbolGroup


@dataclass
class EvalContext:
    """Reusable runtime state for evaluating one compiled model."""

    # Cached interpolator/builder callables (built lazily on first use).
    resources: dict[str, Any] = field(default_factory=dict)
    # Raw resource data from Python-side registry (path -> data dict).
    resource_data: dict[str, dict[str, Any]] = field(default_factory=dict)


def _backend_value(backend: Type[MathBackend[Any]], value: Any) -> Any:
    """Convert a Python literal/container into a backend value."""
    # Use numbers.Integral (excludes bool) to catch np.int64 and other integer types
    if isinstance(value, numbers.Integral) and not isinstance(value, bool):
        return int(value)
    if isinstance(value, float):
        return backend.scalar(float(value))
    shape = getattr(value, "shape", None)
    if shape is not None and len(shape) > 1:
        return backend.matrix(value)
    if isinstance(value, list | tuple) and value and isinstance(value[0], list | tuple):
        return backend.matrix(value)
    return backend.vector(value)


def _expr_node_value(node: PyExprNode) -> Any:
    """Extract literal value from a PyExprNode."""
    value = node.value
    if value is None:
        raise ValueError("Literal PyExprNode has no value")
    return value


def lower_expr_node(
    backend: Type[MathBackend[Any]],
    node: PyExprNode,
    env: dict[str, Any],
    context: EvalContext | None = None,
) -> Any:
    """Evaluate a PyExprNode tree with a concrete MathBackend."""
    kind = node.kind
    if kind == "signal":
        path = node.path or ""
        if path and path in env:
            return env[path]
        name = node.name or ""
        if name and name in env:
            return env[name]
        inner = node.expr
        if inner is not None:
            return lower_expr_node(backend, inner, env, context)
        raise KeyError(f"No runtime value for signal '{path or name}'.")
    elif kind == "expr":
        op = node.op
        if op is None:
            raise ValueError("Expr node has no op")
        spec = get_op_spec(op)
        args = [
            lower_expr_node(backend, arg, env, context) for arg in (node.args or [])
        ]
        kwargs = {
            key: lower_expr_node(backend, arg, env, context)
            for key, arg in (node.kwargs or {}).items()
        }

        if op == "const":
            node_args = node.args
            if node_args:
                return _backend_value(backend, _expr_node_value(node_args[0]))
            raise ValueError("const expr has no args")
        if op == "identity":
            return args[0]
        if op == "add":
            return args[0] + args[1]
        if op == "sub":
            return args[0] - args[1]
        if op == "mul":
            return args[0] * args[1]
        if op == "truediv":
            return args[0] / args[1]
        if op == "matmul":
            return args[0] @ args[1]
        if op == "pow":
            return backend.power(args[0], args[1])
        if op == "neg":
            return -args[0]
        if op == "getitem":
            return args[0][args[1]]
        if op == "transpose":
            return args[0].T

        if op == "resource_call":
            resource_node = (node.kwargs or {}).get("resource")
            if resource_node is None or resource_node.kind != "resource":
                raise ValueError(
                    "resource_call requires a resource declaration in kwargs."
                )
            resource_path = resource_node.path
            if context is not None and resource_path in context.resources:
                return context.resources[resource_path](args)

            if context is None or resource_path not in context.resource_data:
                raise ValueError(
                    f"Resource '{resource_path}' data not registered. "
                    "Ensure resources are declared before compilation."
                )

            raw_data = context.resource_data[resource_path]
            resource_kind = str(resource_node.resource_kind or "").lower()
            if resource_kind != "interpolator":
                raise NotImplementedError(
                    f"Unsupported FlyRuler resource kind "
                    f"'{resource_node.resource_kind}'."
                )
            grid_points = [
                backend.asarray(grid) for grid in raw_data.get("grid_points", [])
            ]
            values = backend.asarray(raw_data.get("values"))
            fn = backend.create_interpolator(
                grid_points=grid_points,
                values=values,
                method=raw_data.get("method", "linear"),
                n_out=raw_data.get("n_out"),
                name=resource_node.name,
            )
            if context is not None:
                context.resources[resource_path] = fn
            return fn(args)

        target = spec.backend_name or spec.name
        try:
            fn = getattr(backend, target)
        except AttributeError as exc:
            raise AttributeError(
                f"MathBackend '{backend.__name__}' does not implement "
                f"FlyRuler op '{op}' lowered as '{target}'."
            ) from exc
        return fn(*args, **kwargs)
    elif kind == "literal":
        return _backend_value(backend, _expr_node_value(node))
    elif kind == "list":
        return [
            lower_expr_node(backend, item, env, context) for item in (node.items or [])
        ]
    elif kind == "resource":
        return node
    return node


def lower_named_exprs(
    backend: Type[MathBackend[Any]],
    exprs: dict[str, PyExprNode],
    env: dict[str, Any],
    context: EvalContext | None = None,
) -> dict[str, Any]:
    """Evaluate a dict of named PyExprNode trees."""
    return {
        name: lower_expr_node(backend, node, env, context)
        for name, node in exprs.items()
    }


def block_env(
    ctx: Any,  # PyBlockContext
    t: Any,
    *,
    x: SymbolGroup | None = None,
    xd: SymbolGroup | None = None,
    u: SymbolGroup | None = None,
    p: SymbolGroup | None = None,
) -> dict[str, Any]:
    """Build a signal-path → runtime value environment for a block.

    Accepts a PyBlockContext (Rust-backed) and extracts signal names
    from its typed getters.
    """
    env: dict[str, Any] = {"t": t}

    if u is not None:
        for port_name, _source_path in ctx.input_routes:
            if port_name in u:
                env[port_name] = u[port_name]

    if x is not None:
        for state_name, _start, _size, _shape in ctx.state_slices:
            if state_name in x:
                env[state_name] = x[state_name]

    if xd is not None:
        for dstate_name, _start, _size, _shape in ctx.discrete_state_slices:
            if dstate_name in xd:
                env[dstate_name] = xd[dstate_name]

    if p is not None:
        for param_name, _start, _size, _shape in ctx.param_slices:
            if param_name in p:
                env[param_name] = p[param_name]

    return env


def eval_outputs(
    backend: Type[MathBackend[Any]],
    block: PyBlockProgram,
    env: dict[str, Any],
    context: EvalContext | None = None,
) -> dict[str, Any]:
    """Evaluate block output expressions."""
    context = context or EvalContext()
    state_exprs = (
        getattr(block, "state_outputs", None)
        if not isinstance(block, dict)
        else block.get("state_outputs", {})
    )
    input_exprs = (
        getattr(block, "input_outputs", None)
        if not isinstance(block, dict)
        else block.get("input_outputs", {})
    )
    output_exprs = {**(state_exprs or {}), **(input_exprs or {})}
    result: dict[str, Any] = {}
    for name, expr_node in output_exprs.items():
        try:
            result[name] = lower_expr_node(backend, expr_node, env, context)
        except KeyError:
            continue
    return result


def eval_dynamics(
    backend: Type[MathBackend[Any]],
    block: PyBlockProgram,
    env: dict[str, Any],
    context: EvalContext | None = None,
) -> dict[str, Any]:
    """Evaluate dynamics expressions.

    Returns dict of `{state_local_name: value}` using Rust-provided local names.
    Empty entries list is valid (block has no dynamics).
    """
    entries = (
        getattr(block, "dynamics_entries", None)
        if not isinstance(block, dict)
        else block.get("dynamics_entries")
    )
    entries = entries or []
    return {
        entry.name: lower_expr_node(backend, entry.expr, env, context)
        for entry in entries
    }


def eval_next_step(
    backend: Type[MathBackend[Any]],
    block: PyBlockProgram,
    env: dict[str, Any],
    context: EvalContext | None = None,
) -> dict[str, Any]:
    """Evaluate next_step expressions.

    Empty entries list is valid (block has no discrete states).
    """
    entries = (
        getattr(block, "next_step_entries", None)
        if not isinstance(block, dict)
        else block.get("next_step_entries")
    )
    entries = entries or []
    return {
        entry.name: lower_expr_node(backend, entry.expr, env, context)
        for entry in entries
    }


def eval_effects(
    backend: Type[MathBackend[Any]],
    block: PyBlockProgram,
    env: dict[str, Any],
    context: EvalContext | None = None,
) -> dict[str, Any]:
    """Evaluate effects."""
    effects = (
        getattr(block, "effects", None)
        if not isinstance(block, dict)
        else block.get("effects", {})
    )
    effects = effects or {}
    result: dict[str, Any] = {}
    for effect_name, expr_node in effects.items():
        result[effect_name] = lower_expr_node(backend, expr_node, env, context)
    return result


def eval_constraints(
    backend: Type[MathBackend[Any]],
    block: PyBlockProgram,
    env: dict[str, Any],
    x: SymbolGroup,
    context: EvalContext | None = None,
) -> dict[str, Any]:
    """Evaluate constraint expressions and apply to state."""
    entries = (
        getattr(block, "constraint_entries", None)
        if not isinstance(block, dict)
        else block.get("constraint_entries")
    )
    entries = entries or []
    result = dict(x)  # copy current state
    for entry in entries:
        result[entry.name] = lower_expr_node(backend, entry.expr, env, context)
    return result
