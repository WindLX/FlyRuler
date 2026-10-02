"""建模与 std 工程专题的隔离进程验收。"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


@pytest.mark.parametrize(
    "script",
    [
        "core/dsl.py",
        "core/expressions.py",
        "std/blocks.py",
        "std/wind.py",
        "std/rotation_matrix_6dof.py",
        "std/linear_system.py",
    ],
)
def test_topic_example_runs_in_temporary_directory(script: str) -> None:
    with TemporaryDirectory(prefix="flyruler-topic-") as directory:
        result = subprocess.run(
            [sys.executable, str(EXAMPLES / script)],
            cwd=directory,
            env=os.environ | {"JAX_PLATFORMS": "cpu", "JAX_ENABLE_X64": "true"},
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    assert result.returncode == 0, result.stdout + result.stderr
