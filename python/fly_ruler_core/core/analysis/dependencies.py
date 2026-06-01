"""Static analysis helpers for Signal-first IR."""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from typing import Any, Literal

from ..ir.expr import Expr, Signal
from ..ir.metadata import (
    BlockInterface,
    DiscreteStateSpec,
    InputSpec,
    OutputSpec,
    ParamSpec,
    StateSpec,
)
from ..ir.model import BlockIR


def signal_refs(value: Any, *, expand_outputs: bool = False) -> set[Signal]:
    """Return all physical Signal references used by an expression tree."""
    refs: set[Signal] = set()
    if isinstance(value, Signal):
        if value.kind == "output" and expand_outputs and value.expr is not None:
            refs |= signal_refs(value.expr, expand_outputs=expand_outputs)
            return refs
        if value.kind not in {"expr", "const", "system_output"}:
            refs.add(value)
            return refs
        if value.expr is not None:
            refs |= signal_refs(value.expr, expand_outputs=expand_outputs)
    elif isinstance(value, Expr):
        for arg in value.args:
            refs |= signal_refs(arg, expand_outputs=expand_outputs)
        for arg in value.kwargs.values():
            refs |= signal_refs(arg, expand_outputs=expand_outputs)
    elif isinstance(value, Mapping):
        for arg in value.values():
            refs |= signal_refs(arg, expand_outputs=expand_outputs)
    elif isinstance(value, Iterable) and not isinstance(value, str | bytes):
        for arg in value:
            refs |= signal_refs(arg, expand_outputs=expand_outputs)
    return refs


def output_source(sig: Signal) -> Literal["state", "input"]:
    """Infer whether an output can be restored without current inputs."""
    refs = signal_refs(sig, expand_outputs=True)
    return (
        "input"
        if any(ref.kind in {"input", "system_input"} for ref in refs)
        else "state"
    )


def block_interface_from_ir(node: BlockIR) -> BlockInterface:
    """Build a block interface spec from a BlockIR declaration."""
    spec = BlockInterface()
    spec.inputs = {
        name: InputSpec(
            name=name,
            dim=sig.dim,
            dtype=sig.dtype,
            unit=sig.unit,
            description=sig.description,
        )
        for name, sig in node.inputs.items()
    }
    spec.outputs = {
        name: OutputSpec(
            name=name,
            dim=sig.dim,
            dtype=sig.dtype,
            unit=sig.unit,
            description=sig.description,
            source=output_source(sig),
        )
        for name, sig in node.outputs.items()
    }
    spec.states = {
        name: StateSpec(
            name=name,
            dim=sig.dim,
            dtype=sig.dtype,
            unit=sig.unit,
            description=sig.description,
            manifold=sig.manifold,
        )
        for name, sig in node.states.items()
    }
    spec.discrete_states = {
        name: DiscreteStateSpec(
            name=name,
            dim=sig.dim,
            dtype=sig.dtype,
            unit=sig.unit,
            description=sig.description,
        )
        for name, sig in node.discrete_states.items()
    }
    spec.params = {
        name: ParamSpec(
            name=name,
            dim=sig.dim,
            dtype=sig.dtype,
            unit=sig.unit,
            description=sig.description,
            default=sig.default,
        )
        for name, sig in node.params.items()
    }
    return spec
