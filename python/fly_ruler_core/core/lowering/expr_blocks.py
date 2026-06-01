"""Lowering helpers for Signal-first IR."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, cast

from ..analysis import signal_refs
from ..ir.expr import Expr, Signal
from ..ir.model import BlockIR


def needs_expr_block(sig: Signal) -> bool:
    """Return true when a root expression needs a synthetic topology node."""
    return (
        sig.kind in {"expr", "const", "output", "system_output"}
        and sig.expr is not None
    )


def block_local_name(path: str) -> str:
    """Return the final block key from a full IR path."""
    return path.split(".")[-1]


def auto_expr_block(name: str, expr_sig: Signal) -> BlockIR:
    """Create a synthetic block that evaluates a system-level expression."""
    refs = sorted(signal_refs(expr_sig), key=lambda sig: sig.path or sig.name)
    comp = BlockIR(type_id="Expr", key=name, path=f"Root.{name}")

    rewritten: dict[Signal, Signal] = {}
    for idx, ref in enumerate(refs):
        input_name = f"in{idx}"
        in_sig = Signal(
            name=input_name,
            dim=ref.dim,
            dtype=ref.dtype,
            unit=ref.unit,
            description=ref.description,
            kind="input",
            path=f"{comp.path}::{input_name}",
            owner=comp,
        )
        comp.inputs[input_name] = in_sig
        rewritten[ref] = in_sig

    out_sig = Signal(
        name="out",
        dim=expr_sig.dim,
        dtype=expr_sig.dtype,
        unit=expr_sig.unit,
        description=expr_sig.description,
        kind="output",
        path=f"{comp.path}::out",
        expr=rewrite_expr(expr_sig, rewritten).expr,
        owner=comp,
    )
    comp.outputs["out"] = out_sig
    return comp


def rewrite_expr(value: Any, mapping: Mapping[Signal, Signal]) -> Any:
    """Replace Signal references in an expression tree."""
    if isinstance(value, Signal):
        if value in mapping:
            return mapping[value]
        if value.expr is None:
            return value
        sig = Signal(
            name=value.name,
            dim=value.dim,
            dtype=value.dtype,
            unit=value.unit,
            description=value.description,
            kind=value.kind,
            path=value.path,
            default=value.default,
            manifold=value.manifold,
            owner=value.owner,
        )
        sig.expr = cast(Expr, rewrite_expr(value.expr, mapping))
        return sig
    if isinstance(value, Expr):
        return Expr(
            op=value.op,
            args=tuple(rewrite_expr(arg, mapping) for arg in value.args),
            kwargs={
                key: rewrite_expr(arg, mapping) for key, arg in value.kwargs.items()
            },
            shape=value.shape,
            dtype=value.dtype,
        )
    if isinstance(value, list):
        return [rewrite_expr(arg, mapping) for arg in value]
    if isinstance(value, tuple):
        return tuple(rewrite_expr(arg, mapping) for arg in value)
    if isinstance(value, dict):
        return {key: rewrite_expr(arg, mapping) for key, arg in value.items()}
    return value
