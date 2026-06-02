"""Serialize FlyRuler IR for inspection and graph visualization.

Reads from Rust-backed PyIrBuilder / PySystemIr directly via schema dict.
"""

from __future__ import annotations

from pathlib import Path

from .._core import PyIrBuilder, PySystemIr
from .schema import SystemSchema


def dump_system(source: PyIrBuilder | PySystemIr) -> SystemSchema:
    """Serialize a PyIrBuilder or PySystemIr to the canonical schema."""
    if isinstance(source, (PyIrBuilder, PySystemIr)):
        raw = source.to_schema_dict()
    else:
        raise TypeError(f"Expected PyIrBuilder or PySystemIr, got {type(source)!r}")
    return SystemSchema.model_validate(raw)


def dump_system_to_file(source: PyIrBuilder | PySystemIr, filepath: str | Path) -> Path:
    """Serialize IR and write JSON to a file."""
    filepath = Path(filepath)
    data = dump_system(source)
    filepath.write_text(data.to_json(indent=2, by_alias=True))
    return filepath
