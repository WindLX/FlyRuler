"""Serialize FlyRuler IR for inspection and graph visualization.

Reads from Rust-backed PyIrBuilder / PySystemIr directly via schema dict.
No Pydantic validation — Rust `to_schema_dict()` is the canonical source.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ._core import PyIrBuilder, PySystemIr


def dump_system(source: PyIrBuilder | PySystemIr) -> dict[str, Any]:
    """Serialize a PyIrBuilder or PySystemIr to a canonical schema dict."""
    if isinstance(source, (PyIrBuilder, PySystemIr)):
        return source.to_schema_dict()
    raise TypeError(f"Expected PyIrBuilder or PySystemIr, got {type(source)!r}")


def dump_system_to_file(source: PyIrBuilder | PySystemIr, filepath: str | Path) -> Path:
    """Serialize IR and write JSON to a file."""
    import json

    filepath = Path(filepath)
    data = dump_system(source)
    filepath.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    return filepath
