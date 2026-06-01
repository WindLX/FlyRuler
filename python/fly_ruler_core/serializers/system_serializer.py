"""Serialize FlyRuler SystemIR for inspection and graph visualization."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np

from ..core import SystemIR
from ..core.analysis import block_interface_from_ir
from ..core.ir.expr import Expr, ResourceIR, Signal
from .schema import (
    BlockSchema,
    ConnectionSchema,
    PortSchema,
    ResourceSchema,
    SystemSchema,
)


def _jsonable(value: Any) -> Any:
    """
    Recursively convert numpy arrays and scalars into JSON-serializable Python types.
    """
    if isinstance(value, np.ndarray):
        return value.tolist()
    if isinstance(value, np.generic):
        return value.item()
    if isinstance(value, dict):
        return {k: _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(v) for v in value]
    if isinstance(value, tuple):
        return list(_jsonable(v) for v in value)
    if isinstance(value, slice):
        return str(value)
    return value


def _dump_expr_value(value: Any) -> Any:
    if isinstance(value, Signal):
        return {
            "kind": "signal",
            "name": value.name,
            "path": value.path,
            "signal_kind": value.kind,
            "dim": value.dim,
            "dtype": value.dtype,
            "unit": value.unit,
            "description": value.description,
            "expr": _dump_expr_value(value.expr) if value.expr is not None else None,
        }
    if isinstance(value, Expr):
        return {
            "kind": "expr",
            "op": value.op,
            "args": [_dump_expr_value(arg) for arg in value.args],
            "kwargs": {
                key: _dump_expr_value(_jsonable(arg))
                for key, arg in value.kwargs.items()
            },
            "shape": value.shape,
            "dtype": value.dtype,
        }
    if isinstance(value, ResourceIR):
        return {
            "kind": "resource",
            "path": value.path,
            "name": value.name,
            "resource_kind": value.kind,
            "data": _jsonable(value.data),
        }
    if isinstance(value, list | tuple):
        return [_dump_expr_value(item) for item in value]
    if isinstance(value, dict):
        return {key: _dump_expr_value(_jsonable(item)) for key, item in value.items()}
    return _jsonable(value)


def _dump_system_port(sig: Signal) -> PortSchema:
    return PortSchema(
        name=sig.name,
        path=sig.path,
        dim=sig.dim,
        dtype=sig.dtype,
        unit=sig.unit,
        description=sig.description,
        expr=_dump_expr_value(sig.expr) if sig.expr is not None else None,
    )


def dump_system(system_ir: SystemIR) -> SystemSchema:
    """Serialize a traced SystemIR."""
    blocks = {
        path: BlockSchema(
            key=block.key,
            type_id=block.type_id,
            config=_jsonable(block.config.model_dump())
            if block.config is not None
            else {},
            interface=_jsonable(block_interface_from_ir(block).model_dump()),
            outputs={
                name: _dump_expr_value(sig) for name, sig in block.outputs.items()
            },
            dynamics={
                state.path: _dump_expr_value(expr)
                for state, expr in block.dynamics.items()
            },
            next_step={
                state.path: _dump_expr_value(expr)
                for state, expr in block.next_step.items()
            },
            constraints={
                state.path: _dump_expr_value(expr)
                for state, expr in block.constraints.items()
            },
            effects={
                name: _dump_expr_value(expr) for name, expr in block.effects.items()
            },
        )
        for path, block in system_ir.blocks.items()
    }

    resources = {
        path: ResourceSchema(
            path=res.path,
            name=res.name,
            kind=res.kind,
            data=_jsonable(res.data),
        )
        for path, res in system_ir.resources.items()
    }

    return SystemSchema(
        name=system_ir.name,
        blocks=blocks,
        connections=[
            ConnectionSchema(src=conn.src.path, dst=conn.dst.path)
            for conn in system_ir.connections
        ],
        system_inputs=[_dump_system_port(sig) for sig in system_ir.inputs.values()],
        system_outputs=[_dump_system_port(sig) for sig in system_ir.outputs.values()],
        resources=resources,
        implicit_connections=_infer_implicit_connections(system_ir),
    )


def _infer_implicit_connections(ir: SystemIR) -> list[ConnectionSchema]:
    """从 system outputs 的 expr (identity) 解析出隐式连接。

    fr.outputs(y=block.out) 不在 SystemIR.connections 中，
    但 system_output Signal 的 expr 为 Expr("identity", (source_signal,))。
    通过 source_signal.path 生成 ConnectionSchema 供 fly_ruler_graph 可视化。
    """

    def _source_path(sig: Signal) -> str | None:
        if sig.expr is None:
            return (
                sig.path if sig.kind not in ("expr", "const", "system_output") else None
            )
        if sig.expr.op == "identity" and len(sig.expr.args) == 1:
            return sig.expr.args[0].path
        return None

    implicit: list[ConnectionSchema] = []
    for out_sig in ir.outputs.values():
        src = _source_path(out_sig)
        if src:
            implicit.append(ConnectionSchema(src=src, dst=out_sig.path))
    return implicit


def dump_system_to_file(system_ir: SystemIR, filepath: str | Path) -> Path:
    """Serialize SystemIR and write JSON to a file."""
    filepath = Path(filepath)
    data = dump_system(system_ir)
    filepath.write_text(data.to_json(indent=2, by_alias=True))
    return filepath
