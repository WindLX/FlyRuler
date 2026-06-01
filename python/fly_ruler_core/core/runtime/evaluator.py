"""Runtime evaluator for Signal-first IR."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Literal, Type, cast

from ..analysis import signal_refs
from ..ir.expr import Expr, ResourceIR, Signal
from ..ir.metadata import BlockInterface
from ..ir.model import BlockIR
from ..ir.ops import get_op
from .backend import MathBackend
from .types import Symbol, SymbolGroup


@dataclass
class EvalContext:
    """Reusable runtime state for evaluating one compiled model."""

    resources: dict[str, Any] = field(default_factory=dict)


def backend_value(backend: Type[MathBackend[Any]], value: Any) -> Any:
    """Convert a Python literal/container into a backend value."""
    shape = getattr(value, "shape", None)
    if isinstance(value, int | float):
        return backend.scalar(float(value))
    if shape is not None and len(shape) > 1:
        return backend.matrix(value)
    if isinstance(value, list | tuple) and value and isinstance(value[0], list | tuple):
        return backend.matrix(value)
    return backend.vector(value)


def eval_expr(
    backend: Type[MathBackend[Any]],
    value: Any,
    env: Mapping[Signal, Any],
    context: EvalContext | None = None,
) -> Any:
    """Evaluate a Signal/Expr tree with a concrete MathBackend."""
    context = context or EvalContext()
    if isinstance(value, Signal):
        if value in env:
            return env[value]
        if value.expr is not None:
            return eval_expr(backend, value.expr, env, context)
        raise KeyError(f"No runtime value for signal '{value.path or value.name}'.")

    if isinstance(value, Expr):
        op = value.op
        spec = get_op(op)
        args = [eval_expr(backend, arg, env, context) for arg in value.args]
        kwargs = {
            key: eval_expr(backend, arg, env, context)
            for key, arg in value.kwargs.items()
        }

        if op == "const":
            return backend_value(backend, value.args[0])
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
            resource = cast(ResourceIR, value.kwargs["resource"])
            if resource.kind != "interpolator":
                raise ValueError(f"Unsupported resource kind: {resource.kind}")
            interp = context.resources.get(resource.path)
            if interp is None:
                interp = backend.create_interpolator(
                    resource.data["grid_points"],
                    resource.data["values"],
                    method=resource.data["method"],
                    n_out=resource.data["n_out"],
                    name=resource.path,
                )
                context.resources[resource.path] = interp
            return interp(args)

        target = spec.target
        try:
            fn = getattr(backend, target)
        except AttributeError as exc:
            raise AttributeError(
                f"MathBackend '{backend.__name__}' does not implement "
                f"FlyRuler op '{op}' lowered as '{target}'."
            ) from exc
        return fn(*args, **kwargs)

    if isinstance(value, list):
        return [eval_expr(backend, item, env, context) for item in value]
    if isinstance(value, tuple):
        return tuple(eval_expr(backend, item, env, context) for item in value)
    if isinstance(value, dict):
        return {
            key: eval_expr(backend, item, env, context) for key, item in value.items()
        }
    return value


def block_env(
    block: BlockIR,
    t: Symbol,
    *,
    x: SymbolGroup[Symbol] | None = None,
    xd: SymbolGroup[Symbol] | None = None,
    u: SymbolGroup[Symbol] | None = None,
    p: SymbolGroup[Symbol] | None = None,
) -> dict[Signal, Symbol]:
    """Build a Signal -> runtime value environment for a block."""
    env: dict[Signal, Symbol] = {}
    for name, sig in block.inputs.items():
        if u is not None and name in u:
            env[sig] = u[name]
    for name, sig in block.states.items():
        if x is not None and name in x:
            env[sig] = x[name]
    for name, sig in block.discrete_states.items():
        if xd is not None and name in xd:
            env[sig] = xd[name]
    for name, sig in block.params.items():
        if p is not None and name in p:
            env[sig] = p[name]
    env[Signal("t", kind="const")] = t
    return env


def eval_outputs(
    backend: Type[MathBackend[Any]],
    block: BlockIR,
    interface: BlockInterface,
    source: Literal["state", "input"],
    env: Mapping[Signal, Any],
    context: EvalContext | None = None,
) -> SymbolGroup[Any]:
    """Evaluate block outputs with a requested dependency source."""
    result: SymbolGroup[Any] = SymbolGroup()
    for name, sig in block.outputs.items():
        if interface.outputs[name].source == source:
            result[name] = eval_expr(backend, sig, env, context)
    return result


def eval_dynamics(
    backend: Type[MathBackend[Any]],
    block: BlockIR,
    env: Mapping[Signal, Any],
    context: EvalContext | None = None,
) -> SymbolGroup[Any]:
    """Evaluate continuous state derivatives."""
    return SymbolGroup(
        {
            sig.name: eval_expr(backend, value, env, context)
            for sig, value in block.dynamics.items()
        }
    )


def eval_next_step(
    backend: Type[MathBackend[Any]],
    block: BlockIR,
    env: Mapping[Signal, Any],
    context: EvalContext | None = None,
) -> SymbolGroup[Any]:
    """Evaluate discrete state next values."""
    return SymbolGroup(
        {
            sig.name: eval_expr(backend, value, env, context)
            for sig, value in block.next_step.items()
        }
    )


def eval_constraints(
    backend: Type[MathBackend[Any]],
    block: BlockIR,
    env: Mapping[Signal, Any],
    x: SymbolGroup[Any],
    context: EvalContext | None = None,
) -> SymbolGroup[Any]:
    """Evaluate constrained continuous states."""
    constrained = SymbolGroup(dict(x))
    for sig, value in block.constraints.items():
        constrained[sig.name] = eval_expr(backend, value, env, context)
    return constrained


def eval_effects(
    backend: Type[MathBackend[Any]],
    block: BlockIR,
    env: Mapping[Signal, Any],
    context: EvalContext | None = None,
) -> dict[str, Any]:
    """Evaluate named monitor effects."""
    return {
        name: eval_expr(backend, value, env, context)
        for name, value in block.effects.items()
    }


def effects_need_inputs(block: BlockIR) -> bool:
    """Return true if any effect references current block inputs."""
    return any(
        any(ref.kind == "input" for ref in signal_refs(value))
        for value in block.effects.values()
    )
