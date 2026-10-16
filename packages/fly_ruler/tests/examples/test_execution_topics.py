"""编译、运行已交付的 core/std 专题脚本，并隔离其缓存与结果文件。"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"


@pytest.mark.parametrize(
    ("script", "expected_outputs"),
    [
        ("core/compile.py", ("cache", "casadi-artifact")),
        ("core/operators.py", ("cache", "saved")),
        ("core/runtime.py", ("cache",)),
        ("core/flow.py", ("cache",)),
        ("core/subnormal.py", ("cache", "report.json")),
        ("core/discrete_sampling.py", ("cache",)),
        ("core/artifacts.py", ("cpp-project", "px4-module")),
        ("std/record.py", ("sync", "batch", "async")),
        ("std/solvers.py", ("cache",)),
        ("std/loops.py", ("cache",)),
    ],
)
def test_execution_topic_runs_and_writes_only_to_requested_output(
    script: str,
    expected_outputs: tuple[str, ...],
) -> None:
    with TemporaryDirectory(prefix="flyruler-topic-test-") as directory:
        root = Path(directory)
        output = root / "saved-output"
        result = subprocess.run(
            [sys.executable, str(EXAMPLES / script), "--output", str(output)],
            cwd=root,
            env=os.environ | {"JAX_PLATFORMS": "cpu", "JAX_ENABLE_X64": "true"},
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert output.is_dir()
        assert all((output / name).exists() for name in expected_outputs)
        assert set(root.iterdir()) == {output}


def test_native_topic_defaults_to_help_without_building() -> None:
    with TemporaryDirectory(prefix="flyruler-native-help-") as directory:
        result = subprocess.run(
            [sys.executable, str(EXAMPLES / "core/native.py")],
            cwd=directory,
            capture_output=True,
            text=True,
            timeout=30,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "--native" in result.stdout
        assert list(Path(directory).iterdir()) == []


def test_default_compile_output_is_removed_after_success() -> None:
    with TemporaryDirectory(prefix="flyruler-default-output-") as directory:
        result = subprocess.run(
            [sys.executable, str(EXAMPLES / "core/compile.py")],
            cwd=directory,
            env=os.environ | {"JAX_PLATFORMS": "cpu", "JAX_ENABLE_X64": "true"},
            capture_output=True,
            text=True,
            timeout=180,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert list(Path(directory).iterdir()) == []


@pytest.mark.skipif(
    os.environ.get("FLYRULER_TEST_NATIVE_EXAMPLES") != "1",
    reason="set FLYRULER_TEST_NATIVE_EXAMPLES=1 to build native extensions",
)
def test_native_targets_build_and_execute() -> None:
    with TemporaryDirectory(prefix="flyruler-native-build-") as directory:
        output = Path(directory) / "native-output"
        result = subprocess.run(
            [
                sys.executable,
                str(EXAMPLES / "core/native.py"),
                "--native",
                "--output",
                str(output),
            ],
            cwd=directory,
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert "native batch:" in result.stdout


@pytest.mark.skipif(
    os.environ.get("FLYRULER_TEST_CPP_EXAMPLES") != "1",
    reason="set FLYRULER_TEST_CPP_EXAMPLES=1 to run the generated C++ build",
)
def test_cpp_project_exports_and_builds() -> None:
    with TemporaryDirectory(prefix="flyruler-cpp-build-") as directory:
        output = Path(directory) / "codegen-output"
        result = subprocess.run(
            [
                sys.executable,
                str(EXAMPLES / "core/artifacts.py"),
                "--build-cpp",
                "--output",
                str(output),
            ],
            cwd=directory,
            capture_output=True,
            text=True,
            timeout=600,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert (output / "cpp-project" / "build").is_dir()


@pytest.mark.skipif(
    not os.environ.get("FLYRULER_PX4_ROOT"),
    reason="set FLYRULER_PX4_ROOT to build the exported module in PX4 SITL",
)
def test_px4_module_exports_and_builds() -> None:
    with TemporaryDirectory(prefix="flyruler-px4-build-") as directory:
        output = Path(directory) / "codegen-output"
        result = subprocess.run(
            [
                sys.executable,
                str(EXAMPLES / "core/artifacts.py"),
                "--px4-root",
                os.environ["FLYRULER_PX4_ROOT"],
                "--output",
                str(output),
            ],
            cwd=directory,
            capture_output=True,
            text=True,
            timeout=1200,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr
        assert (output / "px4-module" / "README.md").is_file()
