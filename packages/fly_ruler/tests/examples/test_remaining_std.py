"""隔离运行线性设计、离散 Block 与标准大气专题。"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

EXAMPLES = Path(__file__).resolve().parents[2] / "examples" / "std"
BACKEND_ENV = {
    "JAX_PLATFORMS": "cpu",
    "JAX_ENABLE_X64": "true",
    "XLA_PYTHON_CLIENT_PREALLOCATE": "false",
}


def test_linear_design_exercises_public_functions_and_saves_summary() -> None:
    with TemporaryDirectory(prefix="flyruler-linear-design-test-") as directory:
        root = Path(directory)
        output = root / "retained-output"
        result = subprocess.run(
            [
                sys.executable,
                str(EXAMPLES / "linear_design.py"),
                "--output",
                str(output),
            ],
            cwd=root,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "27 个公开函数" in result.stdout
        summary = json.loads(
            (output / "linear_design.json").read_text(encoding="utf-8")
        )
        assert summary["function_count"] == 27
        assert set(root.iterdir()) == {output}


@pytest.mark.parametrize(
    ("script", "expected_marker"),
    (
        ("discrete.py", "Delay 两步输出"),
        ("atmosphere.py", "AtmResult 八字段验证通过"),
    ),
)
def test_discrete_and_atmosphere_topics_run_on_all_backends(
    script: str, expected_marker: str
) -> None:
    with TemporaryDirectory(prefix="flyruler-remaining-std-test-") as directory:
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
            env=os.environ | BACKEND_ENV,
            capture_output=True,
            text=True,
            timeout=360,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert expected_marker in result.stdout
        for backend in ("numpy", "casadi", "jax"):
            assert f"{backend}：" in result.stdout
            assert (output / backend / "artifacts").is_dir()
        assert set(root.iterdir()) == {output}


@pytest.mark.parametrize(
    ("script", "args"),
    (
        ("linear_design.py", ()),
        ("discrete.py", ("--backend", "numpy")),
        ("atmosphere.py", ("--backend", "numpy")),
    ),
)
def test_remaining_std_examples_clean_default_temporary_output(
    script: str, args: tuple[str, ...]
) -> None:
    with TemporaryDirectory(prefix="flyruler-remaining-std-temp-") as directory:
        root = Path(directory)
        result = subprocess.run(
            [sys.executable, str(EXAMPLES / script), *args],
            cwd=root,
            env=os.environ | BACKEND_ENV,
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert list(root.iterdir()) == []
