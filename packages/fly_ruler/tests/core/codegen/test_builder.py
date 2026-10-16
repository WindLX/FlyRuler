"""Tests for the native codegen CMake builder."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import TextIO, cast

import pytest
from fly_ruler_core.codegen.casadi import builder
from fly_ruler_core.progress import _CompilationReporter
from fly_ruler_core.targets import NativeBuildOptions, NativeTarget


def test_msvc_version_probe_uses_help_not_gnu_flag(monkeypatch):
    from fly_ruler_core.targets import NativeBuildOptions

    calls = []
    monkeypatch.setattr(builder.shutil, "which", lambda name: name)

    def run(command, **kwargs):
        calls.append(command)
        return subprocess.CompletedProcess(
            command, 0, stdout="tool version\n", stderr=""
        )

    monkeypatch.setattr(builder.subprocess, "run", run)
    builder.native_toolchain_info(
        NativeBuildOptions(
            cmake_defines={
                "CMAKE_C_COMPILER": "cl.exe",
                "CMAKE_CXX_COMPILER": "cl.exe",
            }
        )
    )
    assert calls == [["cmake", "--version"], ["cl.exe", "/?"], ["cl.exe", "/?"]]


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
        NativeTarget(build=NativeBuildOptions(stream_output=False)),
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
            NativeTarget(build=NativeBuildOptions(stream_output=False)),
            reporter=_CompilationReporter(
                "compile", "test", "native", "summary", color=False
            ),
        )

    output = capsys.readouterr().err
    assert "cmake_configure failed" in output
    assert "fatal configuration error" in output
    assert "configure.log" in output


@pytest.mark.parametrize("batch", [False, True])
@pytest.mark.parametrize("host", ["Linux", "Windows"])
def test_build_options_forward_cmake_arguments(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, batch: bool, host: str
) -> None:
    from fly_ruler_core.targets import NativeBatchTarget, NativeBuildOptions

    calls: list[list[str]] = []
    source = tmp_path / "source with spaces"
    source.mkdir()
    artifact = source / (
        "_fly_ruler_native_test.pyd"
        if host == "Windows"
        else "_fly_ruler_native_test.so"
    )

    def run(cmd: list[str], **_options: object) -> subprocess.CompletedProcess[str]:
        calls.append(cmd)
        if "--build" in cmd:
            configured_source = Path(calls[0][calls[0].index("-S") + 1])
            (configured_source / artifact.name).write_bytes(b"native")
        return subprocess.CompletedProcess(cmd, 0)

    monkeypatch.setattr(builder.shutil, "which", lambda _name: "cmake")
    monkeypatch.setattr(builder.subprocess, "run", run)
    monkeypatch.setattr(builder.platform, "system", lambda: host)
    monkeypatch.setenv("CMAKE_BUILD_PARALLEL_LEVEL", "8")
    options = NativeBuildOptions(
        parallel_jobs=2,
        generator="Ninja",
        verbose=True,
        stream_output=False,
        cmake_defines={
            "CMAKE_C_FLAGS_RELEASE": "-O1 -DNDEBUG",
            "CMAKE_C_COMPILER": "compiler with spaces/cc",
        },
    )
    config = (
        NativeBatchTarget(4, build=options) if batch else NativeTarget(build=options)
    )
    builder.build_native_module(
        source,
        tmp_path / "build",
        config,
        reporter=_CompilationReporter("compile", "test", "native", "quiet"),
    )
    assert calls[0][calls[0].index("-G") + 1] == "Ninja"
    assert "-A" not in calls[0]
    assert "-DCMAKE_C_FLAGS_RELEASE=-O1 -DNDEBUG" in calls[0]
    assert "-DCMAKE_C_COMPILER=compiler with spaces/cc" in calls[0]
    assert f"-DPython_EXECUTABLE={sys.executable}" in calls[0]
    assert calls[1][-3:] == ["--parallel", "2", "--verbose"]


def test_native_options_copy_defines_and_validate() -> None:
    from fly_ruler_core.targets import NativeBuildOptions

    values = {"CMAKE_C_FLAGS_RELEASE": "-O1"}
    options = NativeBuildOptions(cmake_defines=values)
    values["CMAKE_C_FLAGS_RELEASE"] = "-O3"
    assert options.cmake_defines["CMAKE_C_FLAGS_RELEASE"] == "-O1"
    assert hash(NativeTarget()) == hash(NativeTarget())
    assert hash(options) == hash(
        NativeBuildOptions(cmake_defines=dict(options.cmake_defines))
    )
    for jobs in (0, -1):
        with pytest.raises(ValueError, match="parallel_jobs"):
            NativeBuildOptions(parallel_jobs=jobs)
    with pytest.raises(ValueError, match="generator"):
        NativeBuildOptions(generator=" ")
    for key in ("CMAKE_BUILD_TYPE", "Python_EXECUTABLE", "CMAKE_GENERATOR", "-DFOO"):
        with pytest.raises(ValueError):
            NativeBuildOptions(cmake_defines={key: "value"})


def test_windows_stages_long_artifact_path_and_keeps_logs(monkeypatch, tmp_path):
    source = tmp_path / ("a" * 64) / ("b" * 64) / "src"
    source.mkdir(parents=True)
    (source / "CMakeLists.txt").write_text("# candidate\n")
    configured = []
    copies = []
    copy_file = builder.copy_file

    def publish(src, dst, *, stage):
        copies.append((src, dst))
        copy_file(src, dst, stage=stage)

    monkeypatch.setattr(builder, "copy_file", publish)

    def run(command, **options):
        if "-S" in command:
            staged = Path(command[command.index("-S") + 1])
            configured.append(staged)
            assert staged != source
            assert (staged / "CMakeLists.txt").read_text() == "# candidate\n"
        else:
            (configured[0] / "_fly_ruler_native_test.pyd").write_bytes(b"native")
        options["stdout"].write("MSVC build log\n")
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(builder.shutil, "which", lambda name: "cmake")
    monkeypatch.setattr(builder.platform, "system", lambda: "Windows")
    monkeypatch.setattr(builder.subprocess, "run", run)
    result = builder.build_native_module(
        source,
        source.parent / "build",
        NativeTarget(build=NativeBuildOptions(stream_output=False)),
        output_dir=source.parent,
        reporter=_CompilationReporter("compile", "test", "native", "quiet"),
    )
    assert result == source.parent / "_fly_ruler_native_test.pyd"
    assert not list(source.glob("*.pyd"))
    assert result.read_bytes() == b"native"
    assert (source / "configure.log").read_text() == "MSVC build log\n"
    assert (source / "build.log").read_text() == "MSVC build log\n"
    assert not configured[0].exists()
    assert len(copies) == 1
    assert copies[0][1] == result


@pytest.mark.parametrize(
    "variable", ["CC", "CXX", "CFLAGS", "CXXFLAGS", "LDFLAGS", "CMAKE_GENERATOR"]
)
def test_native_environment_changes_build_identity(
    monkeypatch: pytest.MonkeyPatch, variable: str
) -> None:
    from fly_ruler_core.targets import NativeBuildOptions

    monkeypatch.delenv(variable, raising=False)
    monkeypatch.setattr(builder.shutil, "which", lambda name: name)
    monkeypatch.setattr(
        builder.subprocess,
        "run",
        lambda cmd, **_kw: subprocess.CompletedProcess(
            cmd, 0, stdout="tool 1\n", stderr=""
        ),
    )
    options = NativeBuildOptions()
    original = builder.native_toolchain_info(options)
    monkeypatch.setenv(variable, "different-value")
    assert builder.native_toolchain_info(options) != original


def test_native_identity_excludes_scheduling_and_tracks_toolchain_content(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from fly_ruler_core.targets import NativeBuildOptions

    monkeypatch.setattr(builder.shutil, "which", lambda name: name)
    monkeypatch.setattr(
        builder.subprocess,
        "run",
        lambda cmd, **_kw: subprocess.CompletedProcess(
            cmd, 0, stdout="tool 1\n", stderr=""
        ),
    )
    toolchain = tmp_path / "toolchain.cmake"
    toolchain.write_text("# first\n")
    options = NativeBuildOptions(cmake_defines={"CMAKE_TOOLCHAIN_FILE": str(toolchain)})
    original = builder.native_toolchain_info(options)
    monkeypatch.setenv("CMAKE_BUILD_PARALLEL_LEVEL", "8")
    assert (
        builder.native_toolchain_info(
            NativeBuildOptions(
                parallel_jobs=2,
                verbose=True,
                stream_output=False,
                cmake_defines=options.cmake_defines,
            )
        )
        == original
    )
    toolchain.write_text("# second\n")
    assert builder.native_toolchain_info(options) != original
    monkeypatch.setenv("CMAKE_TOOLCHAIN_FILE", str(toolchain))
    env_original = builder.native_toolchain_info(NativeBuildOptions())
    toolchain.write_text("# third\n")
    assert builder.native_toolchain_info(NativeBuildOptions()) != env_original


@pytest.fixture
def cmake_output_source(tmp_path: Path) -> Path:
    """Small real CMake project emitting both streams without a C++ compiler."""
    source = tmp_path / "source"
    source.mkdir()
    extension = ".pyd" if sys.platform == "win32" else ".so"
    (source / "CMakeLists.txt").write_text(
        f"""cmake_minimum_required(VERSION 3.20)
project(output_probe LANGUAGES NONE)
message(STATUS "probe configure stdout")
message("probe configure stderr")
if(FAIL_CONFIGURE)
  message(FATAL_ERROR "probe configure failure")
endif()
add_custom_target(probe ALL
  COMMAND "${{CMAKE_COMMAND}}" "-DFAIL_BUILD=${{FAIL_BUILD}}"
          -P "${{CMAKE_SOURCE_DIR}}/build-step.cmake"
  COMMAND "${{CMAKE_COMMAND}}" -E touch
          "${{CMAKE_BINARY_DIR}}/_fly_ruler_native_probe{extension}"
  VERBATIM)
"""
    )
    (source / "build-step.cmake").write_text(
        """message(STATUS "probe build stdout")
message("probe build stderr")
if(FAIL_BUILD)
  message(FATAL_ERROR "probe build failure")
endif()
"""
    )
    return source


@pytest.mark.parametrize("stream_output", [True, False])
@pytest.mark.parametrize("verbosity", ["quiet", "debug"])
def test_real_cmake_output_streaming(
    cmake_output_source, tmp_path, capsys, stream_output, verbosity
):
    options = (
        NativeBuildOptions()
        if stream_output
        else NativeBuildOptions(stream_output=False)
    )
    assert options.stream_output is stream_output
    builder.build_native_module(
        cmake_output_source,
        tmp_path / "build",
        NativeTarget(build=options),
        reporter=_CompilationReporter(
            "compile", "test", "native", verbosity, color=False
        ),
    )
    captured = capsys.readouterr()
    for stage in ("configure", "build"):
        log = (cmake_output_source / f"{stage}.log").read_text()
        for channel in ("stdout", "stderr"):
            line = f"probe {stage} {channel}"
            assert line in log
            assert captured.out.count(line) == int(stream_output)
            assert captured.err.count(line) == int(
                not stream_output and verbosity == "debug"
            )


@pytest.mark.parametrize("stage", ["configure", "build"])
def test_streamed_cmake_failure_keeps_log_and_error(
    cmake_output_source, tmp_path, capsys, stage
):
    options = NativeBuildOptions(cmake_defines={f"FAIL_{stage.upper()}": "ON"})
    with pytest.raises(subprocess.CalledProcessError) as error:
        builder.build_native_module(
            cmake_output_source,
            tmp_path / "build",
            NativeTarget(build=options),
            reporter=_CompilationReporter("compile", "test", "native", "quiet"),
        )
    captured = capsys.readouterr()
    line = f"probe {stage} failure"
    assert line in captured.out
    assert line in captured.err
    assert line in (cmake_output_source / f"{stage}.log").read_text()
    assert error.value.returncode != 0
