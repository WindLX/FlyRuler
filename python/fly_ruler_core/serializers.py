"""Serialize FlyRuler IR for inspection and graph visualization.

Reads from Rust-backed PyIrBuilder / PySystemIr directly via schema dict.
No Pydantic validation — Rust `to_schema_dict()` is the canonical source.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from ._core import PyIrBuilder, PySystemIr
from .payloads import PayloadMode, transform_payloads_for_serialization


def dump_system(
    source: PyIrBuilder | PySystemIr,
    *,
    payloads: PayloadMode = "external",
    include_exprs: bool = False,
) -> dict[str, Any]:
    """Serialize a PyIrBuilder or PySystemIr to a canonical schema dict."""
    if isinstance(source, (PyIrBuilder, PySystemIr)):
        return cast(
            dict[str, Any],
            transform_payloads_for_serialization(
                source.to_schema_dict(include_exprs=include_exprs),
                mode=payloads,
            ),
        )
    raise TypeError(f"Expected PyIrBuilder or PySystemIr, got {type(source)!r}")


def dump_system_to_file(
    source: PyIrBuilder | PySystemIr,
    filepath: str | Path,
    *,
    payloads: PayloadMode = "external",
    include_exprs: bool = False,
) -> Path:
    """Serialize IR and write JSON to a file."""
    import json

    filepath = Path(filepath)
    data = dump_system(source, payloads=payloads, include_exprs=include_exprs)
    filepath.write_text(json.dumps(data, indent=2, ensure_ascii=False))
    return filepath
