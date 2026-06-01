"""Tests for BlockConfig serialization helpers."""

from __future__ import annotations

import json
from typing import Any

import numpy as np
from fly_ruler_core import BlockConfig, Field


class ArrayConfig(BlockConfig):
    table: Any
    nested: dict[str, Any]


class DumpConfig(BlockConfig):
    visible: int = 1
    hidden: Any = Field(default=None, dump=False)


def test_model_dump_converts_numpy_values() -> None:
    cfg = ArrayConfig(
        table=np.array([[1.0, 2.0], [3.0, 4.0]]),
        nested={
            "scalar": np.float64(1.5),
            "items": [np.array([5, 6]), (np.int64(7),)],
        },
    )

    assert cfg.model_dump() == {
        "table": [[1.0, 2.0], [3.0, 4.0]],
        "nested": {
            "scalar": 1.5,
            "items": [[5, 6], [7]],
        },
    }


def test_model_dump_json_converts_numpy_values() -> None:
    cfg = ArrayConfig(table=np.array([1, 2]), nested={"value": np.float64(3.0)})

    assert json.loads(cfg.model_dump_json()) == {
        "table": [1, 2],
        "nested": {"value": 3.0},
    }


def test_model_dump_can_skip_non_dump_fields() -> None:
    cfg = DumpConfig(visible=2, hidden=np.array([1, 2, 3]))

    assert cfg.model_dump() == {"visible": 2}
    assert cfg.model_dump(include_non_dump=True) == {
        "visible": 2,
        "hidden": [1, 2, 3],
    }
    assert json.loads(cfg.model_dump_json()) == {"visible": 2}


def test_model_dump_skips_nested_non_dump_fields() -> None:
    class NestedConfig(BlockConfig):
        child: DumpConfig

    cfg = NestedConfig(child=DumpConfig(visible=3, hidden=np.array([4, 5])))

    assert cfg.model_dump() == {"child": {"visible": 3}}
    assert cfg.model_dump(include_non_dump=True) == {
        "child": {"visible": 3, "hidden": [4, 5]}
    }
