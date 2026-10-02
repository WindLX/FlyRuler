"""后端扩展示例与严格类型契约验收。"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
PACKAGE = Path(__file__).resolve().parents[2]


def test_backend_extension_example_runs_with_explicit_output() -> None:
    with TemporaryDirectory(prefix="flyruler-extension-") as directory:
        output = Path(directory) / "output"
        result = subprocess.run(
            [
                sys.executable,
                str(EXAMPLES / "core/extensions.py"),
                "--output",
                str(output),
            ],
            cwd=directory,
            env=os.environ | {"JAX_PLATFORMS": "cpu", "JAX_ENABLE_X64": "true"},
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    assert result.returncode == 0, result.stdout + result.stderr
    assert "backend=numpy-adapter" in result.stdout
    assert "state-layout=Root.plant::state" in result.stdout
    assert "layout-file=" in result.stdout
    assert "runtime-zeros=[0.0, 0.0]" in result.stdout
    assert "可请求的 artifact 角色" in result.stdout
    assert "当前 PythonTarget artifact 不含 BUILD_LOG" in result.stdout
    assert "has no 'build_log' file" in result.stdout


def test_extension_contract_examples_pass_strict_mypy() -> None:
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "mypy",
            "--config-file",
            str(PACKAGE / "tests/core/mypy.toml"),
            str(EXAMPLES / "core/extensions.py"),
            str(EXAMPLES / "core/types_contracts.py"),
        ],
        cwd=PACKAGE,
        capture_output=True,
        text=True,
        timeout=120,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
