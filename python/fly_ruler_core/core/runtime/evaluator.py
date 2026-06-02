"""Runtime evaluator for Signal-first IR.

Evaluates expression trees (ExprNode dicts from Rust) with a concrete MathBackend.
Works with dict-based expression nodes and Rust-backed PySignal objects.
"""

from __future__ import annotations

import contextlib
import numbers
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Type

from ..._core import get_op_spec
from .backend import MathBackend
from .types import SymbolGroup


@dataclass
class EvalContext:
    """Reusable runtime state for evaluating one compiled model."""

    resources: dict[str, Any] = field(default_factory=dict)


def _is_slice_dict(value: Any) -> bool:
    return isinstance(value, dict) and value.get("_type") == "slice"


def _slice_from_dict(value: dict[str, Any]) -> slice:
    return slice(value.get("start"), value.get("stop"), value.get("step"))


def backend_value(backend: Type[MathBackend[Any]], value: Any) -> Any:
    """Convert a Python literal/container into a backend value.

    Integers are kept as Python ints because they are used for indexing and
    axis arguments where backend scalars (e.g. 1-d ndarray) would fail.
    Floats are converted to backend scalars for arithmetic operations.
    """
    if _is_slice_dict(value):
        return _slice_from_dict(value)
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


def signal_refs(
    node: dict[str, Any] | Any,
    env: Mapping[str, Any] | None = None,
) -> set[str]:
    """Collect all physical signal paths referenced by an expression tree."""
    refs: set[str] = set()
    if not isinstance(node, dict):
        return refs
    kind = node.get("kind")
    if kind == "signal":
        signal_kind = node.get("signal_kind", "")
        if signal_kind not in ("expr", "const", "system_output"):
            path = node.get("path", "")
            if path:
                refs.add(path)
        inner = node.get("expr")
        if inner is not None:
            refs |= signal_refs(inner, env)
    elif kind == "expr":
        for arg in node.get("args", []):
            refs |= signal_refs(arg, env)
        for arg in node.get("kwargs", {}).values():
            refs |= signal_refs(arg, env)
    elif kind == "list":
        for item in node.get("items", []):
            refs |= signal_refs(item, env)
    return refs


def lower_expr_node(
    backend: Type[MathBackend[Any]],
    node: dict[str, Any] | Any,
    env: dict[str, Any],
    bus: dict[Any, Any] | None = None,
) -> Any:
    """Evaluate an ExprNode tree with a concrete MathBackend."""
    if isinstance(node, dict):
        kind = node.get("kind")
        if kind == "signal":
            # Exact lookup by path or name
            path = node.get("path", "")
            if path and path in env:
                return env[path]
            name = node.get("name", "")
            if name and name in env:
                return env[name]
            # Try the expression wrapper (const signal with inner expr)
            inner = node.get("expr")
            if inner is not None:
                return lower_expr_node(backend, inner, env, bus)
            raise KeyError(f"No runtime value for signal '{path or name}'.")
        elif kind == "expr":
            op = node["op"]
            spec = get_op_spec(op)
            args = [
                lower_expr_node(backend, arg, env, bus) for arg in node.get("args", [])
            ]
            kwargs = {
                key: lower_expr_node(backend, arg, env, bus)
                for key, arg in node.get("kwargs", {}).items()
            }

            if op == "const":
                return backend_value(backend, node.get("args", [None])[0])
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
                # Resource calls are handled via the resource node in kwargs
                pass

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
            return backend_value(backend, node.get("value"))
        elif kind == "list":
            return [
                lower_expr_node(backend, item, env, bus)
                for item in node.get("items", [])
            ]
        elif kind == "resource":
            # Resource reference
            return node
    elif isinstance(node, list):
        return [lower_expr_node(backend, item, env, bus) for item in node]
    elif isinstance(node, tuple):
        return tuple(lower_expr_node(backend, item, env, bus) for item in node)
    return node


def lower_named_exprs(
    backend: Type[MathBackend[Any]],
    exprs: dict[str, dict[str, Any]],
    env: dict[str, Any],
    bus: dict[Any, Any] | None = None,
) -> dict[str, Any]:
    """Evaluate a dict of named ExprNode trees."""
    return {
        name: lower_expr_node(backend, node, env, bus) for name, node in exprs.items()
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
        for port_name, _source_port_id in ctx.input_routes:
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
    block: dict[str, Any],
    env: dict[str, Any],
    context: EvalContext | None = None,
) -> dict[str, Any]:
    """Evaluate block output expressions."""
    context = context or EvalContext()
    state_exprs = block.get("state_outputs", {})
    input_exprs = block.get("input_outputs", {})
    output_exprs = {**state_exprs, **input_exprs}
    result: dict[str, Any] = {}
    for name, expr_node in output_exprs.items():
        with contextlib.suppress(KeyError):
            result[name] = lower_expr_node(backend, expr_node, env)
    return result


def eval_dynamics(
    backend: Type[MathBackend[Any]],
    block: dict[str, Any],
    env: dict[str, Any],
    context: EvalContext | None = None,
) -> dict[str, Any]:
    """Evaluate dynamics expressions.

    Returns dict of {state_local_name: value} by stripping the path prefix
    from dynamics keys (e.g., 'Root.plant::x' -> 'x').
    """
    dynamics = block.get("dynamics", {})
    result: dict[str, Any] = {}
    for state_path, expr_node in dynamics.items():
        state_name = (
            state_path.rsplit("::", 1)[-1] if "::" in state_path else state_path
        )
        try:
            result[state_name] = lower_expr_node(backend, expr_node, env)
        except KeyError:
            result[state_name] = None
    return result


def eval_next_step(
    backend: Type[MathBackend[Any]],
    block: dict[str, Any],
    env: dict[str, Any],
    context: EvalContext | None = None,
) -> dict[str, Any]:
    """Evaluate next_step expressions."""
    next_step = block.get("next_step", {})
    result: dict[str, Any] = {}
    for dstate_path, expr_node in next_step.items():
        dstate_name = (
            dstate_path.rsplit("::", 1)[-1] if "::" in dstate_path else dstate_path
        )
        result[dstate_name] = lower_expr_node(backend, expr_node, env)
    return result


def eval_effects(
    backend: Type[MathBackend[Any]],
    block: dict[str, Any],
    env: dict[str, Any],
    context: EvalContext | None = None,
) -> dict[str, Any]:
    """Evaluate effects (probes)."""
    effects = block.get("effects", {})
    result: dict[str, Any] = {}
    for probe_name, expr_node in effects.items():
        result[probe_name] = lower_expr_node(backend, expr_node, env)
    return result


def eval_constraints(
    backend: Type[MathBackend[Any]],
    block: dict[str, Any],
    env: dict[str, Any],
    x: SymbolGroup,
    context: EvalContext | None = None,
) -> dict[str, Any]:
    """Evaluate constraint expressions and apply to state."""
    constraints = block.get("constraints", {})
    result = dict(x)  # copy current state
    for state_path, expr_node in constraints.items():
        state_name = (
            state_path.rsplit("::", 1)[-1] if "::" in state_path else state_path
        )
        result[state_name] = lower_expr_node(backend, expr_node, env)
    return result
