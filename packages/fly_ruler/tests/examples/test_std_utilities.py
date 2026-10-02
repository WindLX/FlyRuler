"""在隔离进程中执行 std 坐标、旋转和单位专题。"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal

import pytest

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "std"
type BackendName = Literal["numpy", "casadi", "jax"]


@pytest.mark.parametrize("backend", ("numpy", "casadi", "jax"))
@pytest.mark.parametrize(
    ("script", "success"),
    (
        ("coordinates.py", "坐标函数验证通过"),
        ("rotation.py", "旋转函数验证通过"),
    ),
)
def test_coordinate_and_rotation_topics_on_each_backend(
    backend: BackendName, script: str, success: str
) -> None:
    with TemporaryDirectory(prefix="flyruler-std-utilities-") as directory:
        root = Path(directory)
        output = root / "retained-output"
        command = [sys.executable, str(EXAMPLES / script), "--backend", backend]
        if backend != "numpy":
            command.extend(("--output", str(output)))
        result = subprocess.run(
            command,
            cwd=root,
            env=os.environ
            | {
                "JAX_PLATFORMS": "cpu",
                "JAX_ENABLE_X64": "true",
                "XLA_PYTHON_CLIENT_PREALLOCATE": "false",
            },
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert success in result.stdout
        if backend == "numpy":
            assert list(root.iterdir()) == []
        else:
            assert (output / "cache").is_dir()
            assert set(root.iterdir()) == {output}


def test_units_topic_uses_public_scalar_and_vector_conversions() -> None:
    with TemporaryDirectory(prefix="flyruler-std-units-") as directory:
        root = Path(directory)
        result = subprocess.run(
            [sys.executable, str(EXAMPLES / "units.py")],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "单位换算验证通过" in result.stdout
        assert list(root.iterdir()) == []
