"""Tests for the native codegen CMake builder."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import TextIO, cast

import pytest
from fly_ruler_core.codegen.casadi import builder
from fly_ruler_core.progress import _CompilationReporter
from fly_ruler_core.targets import NativeTarget


def test_build_native_module_uses_current_python(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """CMake must bind pybind11 to the interpreter running codegen."""
    source_dir = tmp_path / "src"
    build_dir = tmp_path / "build"
    source_dir.mkdir()
    artifact = source_dir / "_fly_ruler_native_test.so"

    calls: list[list[str]] = []

    def fake_run(
        cmd: list[str], check: bool, **_options: object
    ) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        if "--build" in cmd:
            artifact.write_bytes(b"native")
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(
        "fly_ruler_core.codegen.casadi.builder.shutil.which", lambda _name: "cmake"
    )
    monkeypatch.setattr(
        "fly_ruler_core.codegen.casadi.builder.subprocess.run", fake_run
    )
    monkeypatch.setattr(
        "fly_ruler_core.codegen.casadi.builder.platform.system", lambda: "Linux"
    )

    result = builder.build_native_module(
        source_dir,
        build_dir,
        NativeTarget(),
        reporter=_CompilationReporter("compile", "test", "native", "quiet"),
    )

    assert result == artifact
    configure_cmd = calls[0]
    assert f"-DPython_EXECUTABLE={sys.executable}" in configure_cmd


def test_build_failure_reports_log_tail(
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    source_dir = tmp_path / "src"
    build_dir = tmp_path / "build"
    source_dir.mkdir()

    def fake_run(
        cmd: list[str], check: bool, **options: object
    ) -> subprocess.CompletedProcess[str]:
        output = cast(TextIO, options["stdout"])
        output.write("compiler probe\nfatal configuration error\n")
        return subprocess.CompletedProcess(cmd, 1)

    monkeypatch.setattr(
        "fly_ruler_core.codegen.casadi.builder.shutil.which", lambda _name: "cmake"
    )
    monkeypatch.setattr(
        "fly_ruler_core.codegen.casadi.builder.subprocess.run", fake_run
    )
    monkeypatch.setattr(
        "fly_ruler_core.codegen.casadi.builder.platform.system", lambda: "Linux"
    )

    with pytest.raises(subprocess.CalledProcessError):
        builder.build_native_module(
            source_dir,
            build_dir,
            NativeTarget(),
            reporter=_CompilationReporter(
                "compile", "test", "native", "summary", color=False
            ),
        )

    output = capsys.readouterr().err
    assert "cmake_configure failed" in output
    assert "fatal configuration error" in output
    assert "configure.log" in output
