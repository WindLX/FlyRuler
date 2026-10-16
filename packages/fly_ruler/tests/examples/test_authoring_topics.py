"""低层 builder、Signal 与 declaration handles 的数值和类型契约。"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import numpy as np

EXAMPLE = Path(__file__).parents[2] / "examples" / "core" / "authoring.py"


def test_authoring_example_runs_builder_and_checks_contracts(
    tmp_path: Path,
) -> None:
    output = tmp_path / "artifacts"
    completed = subprocess.run(
        [sys.executable, str(EXAMPLE), "--output", str(output)],
        check=True,
        capture_output=True,
        text=True,
    )
    document = json.loads(completed.stdout)
    evidence = document["evidence"]
    assert evidence["builder_name"] == "AuthoringDemo"
    assert evidence["root_scope"] == "system"
    assert evidence["root_path"] == "Root"
    assert evidence["subsystem_path"] == "Root.plant"
    assert evidence["subsystem_name"] == "plant"
    assert evidence["block_path"] == "Root.plant.operators"
    assert evidence["block_count"] == 1
    assert evidence["blocks"] == [
        ["Root.plant.operators", "operators", "OperatorExample"]
    ]
    assert evidence["resource_paths"] == [
        "Root.plant.operators::_matrix_0",
        "Root.plant.operators::_matrix_1",
        "Root.plant.operators::speed_factor",
    ]
    assert evidence["signal_kind"] == "input"
    assert evidence["signal_name"] == "x"
    assert evidence["signal_path"] == "Root.plant.operators::x"
    assert evidence["signal_dim"] == [2]
    assert evidence["signal_dtype"] == "Float"
    assert evidence["signal_unit"] == "m/s"
    assert evidence["signal_description"] == "待演示的信号"
    assert evidence["signal_transpose_op"] == "transpose"
    assert evidence["configured_type_id"] == "ConfiguredScale"
    assert evidence["system_fn_name"] == "DefinitionProbe"

    values = document["values"]
    expected = {
        "Root::reverse_add": [3.0, 5.0],
        "Root::signal_divide": [1.0, 2.0],
        "Root::reverse_subtract": [8.0, 6.0],
        "Root::reverse_multiply": [4.0, 8.0],
        "Root::reverse_divide": [6.0, 3.0],
        "Root::reverse_power": [4.0, 16.0],
        "Root::negate": [-2.0, -4.0],
        "Root::slice_value": [4.0],
        "Root::greater": [0.0, 1.0],
        "Root::less": [1.0, 0.0],
        "Root::greater_equal": [0.0, 1.0],
        "Root::less_equal": [1.0, 0.0],
        "Root::transpose": [1.0, 3.0, 2.0, 4.0],
        "Root::matmul": [10.0, 22.0],
        "Root::matrix_product": [7.0, 10.0, 15.0, 22.0],
        "Root::reverse_matrix_product": [3.0, 4.0, 1.0, 2.0],
        "Root::resource_sample": [1.4],
        "Root::configured_scale": [6.0, 12.0],
    }
    assert set(values) == set(expected)
    for name, expected_value in expected.items():
        np.testing.assert_allclose(values[name], expected_value, rtol=1e-12, atol=1e-12)
    assert (output / "cache").is_dir()


def test_authoring_example_help() -> None:
    completed = subprocess.run(
        [sys.executable, str(EXAMPLE), "--help"],
        check=True,
        capture_output=True,
        text=True,
    )
    assert "--output" in completed.stdout
