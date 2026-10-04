"""默认 CasADi 环境示例的真实进程验收。"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

EXAMPLE = Path(__file__).resolve().parents[2] / "examples" / "std" / "env.py"


def test_env_example_runs_casadi_and_cleans_temporary_artifacts() -> None:
    with TemporaryDirectory(prefix="flyruler-env-example-") as directory:
        root = Path(directory)
        result = subprocess.run(
            [sys.executable, str(EXAMPLE)],
            cwd=root,
            env=os.environ | {"JAX_ENABLE_X64": "false"},
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "casadi native：x=1.850, xd=5" in result.stdout
        assert "x=1.850, xd=5" in result.stdout
        assert "临时产物已清理" in result.stdout
        assert list(root.iterdir()) == []


def test_env_example_jax_uses_default_float32_and_vmaps_batch_sizes() -> None:
    environment = os.environ.copy()
    environment.pop("JAX_ENABLE_X64", None)
    environment["JAX_PLATFORMS"] = "cpu"
    with TemporaryDirectory(prefix="flyruler-env-jax-example-") as directory:
        root = Path(directory)
        result = subprocess.run(
            [sys.executable, str(EXAMPLE), "--backend", "jax"],
            cwd=root,
            env=environment,
            capture_output=True,
            text=True,
            timeout=240,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "jax jit：float32，x=1.850" in result.stdout
        assert "jax vmap B=1：" in result.stdout
        assert "jax vmap B=4：" in result.stdout
        assert list(root.iterdir()) == []
