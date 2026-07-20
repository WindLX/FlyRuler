"""Tests for the native codegen CMake builder."""

from __future__ import annotations

import sys

from fly_ruler_core.codegen import NativeCodegenSpec
from fly_ruler_core.codegen import native_builder as builder


def test_build_native_module_uses_current_python(monkeypatch, tmp_path):
    """CMake must bind pybind11 to the interpreter running codegen."""
    source_dir = tmp_path / "src"
    build_dir = tmp_path / "build"
    source_dir.mkdir()
    artifact = source_dir / "_fly_ruler_native_test.so"

    calls = []

    def fake_run(cmd: list[str], check: bool, **_options: object) -> None:
        calls.append(cmd)
        if "--build" in cmd:
            artifact.write_bytes(b"native")

    monkeypatch.setattr(builder, "_ensure_cmake", lambda: "cmake")
    monkeypatch.setattr(builder.subprocess, "run", fake_run)
    monkeypatch.setattr(builder.platform, "system", lambda: "Linux")

    result = builder.build_native_module(source_dir, build_dir, NativeCodegenSpec())

    assert result == artifact
    configure_cmd = calls[0]
    assert f"-DPython_EXECUTABLE={sys.executable}" in configure_cmd
