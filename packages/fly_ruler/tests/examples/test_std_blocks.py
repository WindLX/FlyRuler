"""在隔离进程中执行 std 连续与物理 Block 专题。"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "std"


@pytest.mark.parametrize(
    ("script", "markers"),
    (
        (
            "continuous.py",
            (
                "numpy：五种连续 Block",
                "casadi：五种连续 Block",
                "jax：五种连续 Block",
            ),
        ),
        (
            "discrete_state_space.py",
            ("numpy：离散 SS/LPV", "casadi：离散 SS/LPV", "jax：离散 SS/LPV"),
        ),
        (
            "physics.py",
            (
                "numpy：常值/WGS84 重力",
                "casadi：常值/WGS84 重力",
                "jax：常值/WGS84 重力",
            ),
        ),
    ),
)
def test_std_block_topics_run_on_numpy_casadi_and_cpu_jax(
    script: str, markers: tuple[str, ...]
) -> None:
    with TemporaryDirectory(prefix="flyruler-std-block-output-") as directory:
        root = Path(directory)
        output = root / "retained-output"
        result = subprocess.run(
            [
                sys.executable,
                str(EXAMPLES / script),
                "--backend",
                "all",
                "--output",
                str(output),
            ],
            cwd=root,
            env=os.environ
            | {
                "JAX_PLATFORMS": "cpu",
                "JAX_ENABLE_X64": "true",
                "XLA_PYTHON_CLIENT_PREALLOCATE": "false",
            },
            capture_output=True,
            text=True,
            timeout=360,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert all(marker in result.stdout for marker in markers)
        assert {path.name for path in output.iterdir()} == (
            {"numpy", "casadi", "jax", "data"}
            if script == "continuous.py"
            else {"numpy", "casadi", "jax"}
        )
        assert all(
            (output / backend / "artifacts").is_dir()
            for backend in ("numpy", "casadi", "jax")
        )
        assert set(root.iterdir()) == {output}


@pytest.mark.parametrize(
    "script", ("continuous.py", "physics.py", "discrete_state_space.py")
)
def test_std_block_topic_default_output_is_temporary(script: str) -> None:
    with TemporaryDirectory(prefix="flyruler-std-block-temp-") as directory:
        root = Path(directory)
        result = subprocess.run(
            [sys.executable, str(EXAMPLES / script)],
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
        assert (
            "numpy：" if script == "discrete_state_space.py" else "casadi："
        ) in result.stdout
        assert list(root.iterdir()) == []
