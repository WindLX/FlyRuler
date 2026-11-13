"""真实CMake进程输出、失败恢复和native输入拒绝行为。"""

import subprocess
import sys
from pathlib import Path

import pytest
from fly_ruler_core import compiler, targets
from fly_ruler_core.compiler import _native as builder
from fly_ruler_core.compiler._cmake import _resolve_native_configuration
from fly_ruler_core.operation import OperationContext, _CompilationReporter
from fly_ruler_core.targets import NativeBuildOptions, NativeTarget

from .scenarios import FlowSystem


@pytest.mark.parametrize(
    "args",
    [
        ("--build", "elsewhere"),
        ("--install", "elsewhere"),
        ("-Pscript.cmake",),
        ("-E", "capabilities"),
        ("-N",),
        ("--help",),
        ("--version",),
        ("-version",),
        ("--workflow", "x"),
        ("--preset", "x"),
        ("-Selsewhere",),
        ("-B", "elsewhere"),
        ("other-source",),
        ("-DPython_EXECUTABLE:FILEPATH=other",),
        ("-D", "CMAKE_BUILD_TYPE=Debug"),
        ("-DCMAKE_HOME_DIRECTORY=other",),
        ("-DCMAKE_LIBRARY_OUTPUT_DIRECTORY_RELEASE=other",),
        ("-U", "Python*"),
        ("-U", "CMAKE_RUNTIME_OUTPUT_DIRECTORY_RELEASE"),
        ("-D",),
        ("-G",),
        ("--toolchain",),
    ],
)
def test_rejected_configure_request_is_not_published(tmp_path, args):
    """错误请求在生成前失败，不能产生可加载目标或覆盖库自有位置。"""
    program = compiler.prepare(FlowSystem.build("Root"))
    with pytest.raises(ValueError):
        compiler.compile(
            program,
            target=targets.NativeTarget(build=NativeBuildOptions(cmake_args=args)),
            context=OperationContext(store=tmp_path),
        )
    assert not list(tmp_path.rglob("manifest.json"))


@pytest.fixture
def cmake_output_source(tmp_path: Path) -> Path:
    """Small real CMake project emitting both streams with real compiler discovery."""
    source = tmp_path / "source"
    source.mkdir()
    extension = ".pyd" if sys.platform == "win32" else ".so"
    (source / "CMakeLists.txt").write_text(
        f"""cmake_minimum_required(VERSION 3.20)
project(output_probe LANGUAGES CXX C)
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
    options = NativeBuildOptions()
    builder._build_native_module(
        cmake_output_source,
        tmp_path / "build",
        NativeTarget(build=options),
        configuration=_resolve_native_configuration(options, "Release"),
        reporter=_CompilationReporter(
            "compile", "test", "native", verbosity, color=False
        ),
        context=OperationContext(stream_output=stream_output),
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
    options = NativeBuildOptions(cmake_args=(f"-DFAIL_{stage.upper()}=ON",))
    with pytest.raises(subprocess.CalledProcessError) as error:
        builder._build_native_module(
            cmake_output_source,
            tmp_path / "build",
            NativeTarget(build=options),
            configuration=_resolve_native_configuration(options, "Release"),
            reporter=_CompilationReporter("compile", "test", "native", "quiet"),
        )
    captured = capsys.readouterr()
    line = f"probe {stage} failure"
    assert line in captured.out
    assert line in captured.err
    assert line in (cmake_output_source / f"{stage}.log").read_text()
    assert error.value.returncode != 0


def test_windows_stages_long_artifact_path_and_keeps_logs(monkeypatch, tmp_path):
    configuration = _resolve_native_configuration(NativeBuildOptions(), "Release")
    source = tmp_path / ("a" * 64) / ("b" * 64) / "src"
    source.mkdir(parents=True)
    (source / "CMakeLists.txt").write_text("# candidate\n")
    configured = []
    copies = []
    copy_file = builder._copy_file

    def publish(src, dst, *, stage):
        copies.append((src, dst))
        copy_file(src, dst, stage=stage)

    monkeypatch.setattr(builder, "_copy_file", publish)

    def run(command, **options):
        if "-S" in command:
            build = Path(command[command.index("-B") + 1])
            build.mkdir(parents=True, exist_ok=True)
            facts = dict(configuration.metadata["effective"])
            facts["Python_EXECUTABLE"] = sys.executable
            facts_directory = build / "CMakeFiles" / "0"
            facts_directory.mkdir(parents=True)
            for language in ("C", "CXX"):
                (facts_directory / f"CMake{language}Compiler.cmake").write_text(
                    "\n".join(
                        f'set({name} "{value}")'
                        for name, value in facts.items()
                        if name.startswith(f"CMAKE_{language}_COMPILER")
                    )
                )
            (build / "CMakeCache.txt").write_text(
                "\n".join(f"{key}:STRING={value}" for key, value in facts.items())
            )
            staged = Path(command[command.index("-S") + 1])
            configured.append(staged)
            assert staged != source
            assert (staged / "CMakeLists.txt").read_text() == "# candidate\n"
        else:
            (configured[0] / "_fly_ruler_native_test.pyd").write_bytes(b"native")
        options["stdout"].write("MSVC build log\n")
        return subprocess.CompletedProcess(command, 0)

    monkeypatch.setattr(builder.platform, "system", lambda: "Windows")
    monkeypatch.setattr(builder.subprocess, "run", run)
    result, _ = builder._build_native_module(
        source,
        source.parent / "build",
        NativeTarget(build=NativeBuildOptions()),
        output_dir=source.parent,
        configuration=configuration,
        reporter=_CompilationReporter("compile", "test", "native", "quiet"),
        context=OperationContext(stream_output=False),
    )
    assert result == source.parent / "_fly_ruler_native_test.pyd"
    assert not list(source.glob("*.pyd"))
    assert result.read_bytes() == b"native"
    assert (source / "configure.log").read_text() == "MSVC build log\n"
    assert (source / "build.log").read_text() == "MSVC build log\n"
    assert not configured[0].exists()
    assert len(copies) == 1
    assert copies[0][1] == result
