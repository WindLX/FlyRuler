"""配置并构建生成的 native Python 扩展。

artifact 加锁、缓存策略、manifest 与失败保留刻意留在
`fly_ruler_core.artifact_store`；本模块只负责 CMake 进程边界，并返回构建出的
共享库。
"""

from __future__ import annotations

import hashlib
import os
import platform
import shlex
import shutil
import struct
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from fly_ruler_core._filesystem import (
    _copy_file,
    _copy_tree,
    _filesystem_path,
    _normalized_path,
)
from fly_ruler_core.operation import OperationContext, _CompilationReporter
from fly_ruler_core.targets import NativeBatchTarget, NativeBuildOptions, NativeTarget


def _native_cmake_defines(options: NativeBuildOptions) -> dict[str, str]:
    """返回配置变量；toolchain 路径相对调用方工作目录解析。"""
    defines = dict(options.cmake_defines)
    toolchain = defines.get(
        "CMAKE_TOOLCHAIN_FILE", os.environ.get("CMAKE_TOOLCHAIN_FILE")
    )
    if toolchain:
        defines["CMAKE_TOOLCHAIN_FILE"] = str(Path(toolchain).expanduser().resolve())
    return defines


def _native_toolchain_info(options: NativeBuildOptions) -> dict[str, object]:
    """记录 native 构建输入，用于缓存键和 manifest。

    Args:
        options: 本次构建的配置；并发数和日志详细程度不区分产物。

    Returns:
        CMake、C/C++ 编译器身份、显式配置、环境输入及 toolchain 文件摘要。
    """
    defines = _native_cmake_defines(options)
    tools: dict[str, str] = {}
    for label, requested, defaults in (
        ("cmake", None, ("cmake",)),
        (
            "cc",
            defines.get("CMAKE_C_COMPILER", os.environ.get("CC")),
            ("cc", "gcc", "clang", "cl"),
        ),
        (
            "cxx",
            defines.get("CMAKE_CXX_COMPILER", os.environ.get("CXX")),
            ("c++", "g++", "clang++", "cl"),
        ),
    ):
        # CC/CXX may contain fixed compiler arguments; explicit CMake compiler
        # paths can contain spaces and are treated as one executable first.
        command: list[str] = []
        if requested:
            executable = shutil.which(requested)
            if executable is not None:
                command = [executable]
            elif os.name != "nt":
                parts = shlex.split(requested)
                if parts and (executable := shutil.which(parts[0])) is not None:
                    command = [executable, *parts[1:]]
        else:
            for candidate in defaults:
                if (executable := shutil.which(candidate)) is not None:
                    command = [executable]
                    break
        if not command:
            tools[label] = "missing"
            continue
        # cl --version is an unknown option and exits with a missing-source
        # error. Its help entry prints the version banner without compiling.
        version_flag = "/?" if Path(command[0]).stem.casefold() == "cl" else "--version"
        result = subprocess.run(
            [*command, version_flag], check=True, capture_output=True, text=True
        )
        lines = (result.stdout + result.stderr).splitlines()
        tools[label] = (
            f"{Path(command[0]).resolve()}\n{lines[0] if lines else 'unknown'}"
        )

    environment = {
        name: os.environ[name]
        for name in (
            "CC",
            "CXX",
            "CFLAGS",
            "CXXFLAGS",
            "CPPFLAGS",
            "LDFLAGS",
            "CMAKE_GENERATOR",
            "CMAKE_GENERATOR_PLATFORM",
            "CMAKE_GENERATOR_TOOLSET",
            "CMAKE_GENERATOR_INSTANCE",
            "CMAKE_TOOLCHAIN_FILE",
            "CMAKE_C_COMPILER_LAUNCHER",
            "CMAKE_CXX_COMPILER_LAUNCHER",
        )
        if name in os.environ
    }
    toolchain = defines.get("CMAKE_TOOLCHAIN_FILE")
    return {
        **tools,
        "generator": options.generator,
        "cmake_defines": defines,
        "environment": environment,
        "toolchain_sha256": hashlib.sha256(Path(toolchain).read_bytes()).hexdigest()
        if toolchain
        else None,
    }


def _build_native_module(
    source_dir: Path,
    build_dir: Path,
    config: NativeTarget | NativeBatchTarget,
    *,
    output_dir: Path | None = None,
    configure_log: Path | None = None,
    build_log: Path | None = None,
    reporter: _CompilationReporter,
    context: OperationContext | None = None,
) -> Path:
    """配置并构建 native 扩展模块。

    支持 Linux、macOS 与 Windows（MSVC / MinGW）。

    Args:
        source_dir: 含 `CMakeLists.txt` 与生成源码的目录。
        build_dir: CMake 构建目录；Windows 使用独立的短临时工作区，
            避免内容寻址路径叠加 CMake/PDB 路径超过 MSVC 限制。
        output_dir: 正式模块目录；在临时编译目录回收前完成单次复制。
        config: native 构建配置，提供构建类型、详细程度与颜色选项。
        configure_log: configure 阶段的日志路径，默认 `None` 表示写入
            `source_dir/configure.log`。
        build_log: build 阶段的日志路径，默认 `None` 表示写入
            `source_dir/build.log`。
        reporter: 编译报告器，默认 `None` 表示按 `config` 新建一个。

    Returns:
        编译出的共享库路径（`.so` / `.pyd` / `.dll`）。

    Raises:
        RuntimeError: PATH 上找不到 cmake，或构建结束后找不到扩展模块。
        subprocess.CalledProcessError: CMake 的 configure 或 build 阶段返回非零。
    """
    context = context or OperationContext()
    source_dir = _normalized_path(source_dir)
    build_dir = _normalized_path(build_dir)
    destination = _normalized_path(output_dir) if output_dir is not None else source_dir
    configure_log = configure_log or source_dir / "configure.log"
    build_log = build_log or source_dir / "build.log"
    if platform.system() == "Windows":
        # MSVC 的 PDB 路径限制不随 Python 的长路径支持解除。完整源码仍在
        # artifact 中；只把一次性编译放到短目录，装载前复制回正式产物路径。
        with TemporaryDirectory(prefix="fr-native-") as temporary:
            workspace = Path(temporary)
            staged_source = workspace / "src"
            _copy_tree(source_dir, staged_source, stage="stage_native_sources")
            module = _build_native_in_place(
                staged_source,
                workspace / "build",
                config,
                configure_log=configure_log,
                build_log=build_log,
                reporter=reporter,
                context=context,
            )
            result = destination / module.name
            _copy_file(module, result, stage="publish_native_module")
        return result
    module = _build_native_in_place(
        source_dir,
        build_dir,
        config,
        configure_log=configure_log,
        build_log=build_log,
        reporter=reporter,
        context=context,
    )
    result = destination / module.name
    if result != module:
        _copy_file(module, result, stage="publish_native_module")
        _filesystem_path(module).unlink()
    return result


def _build_native_in_place(
    source_dir: Path,
    build_dir: Path,
    config: NativeTarget | NativeBatchTarget,
    *,
    configure_log: Path,
    build_log: Path,
    reporter: _CompilationReporter,
    context: OperationContext,
) -> Path:
    """在指定工作区执行 CMake，日志归调用方的正式 artifact 所有。"""
    cmake = shutil.which("cmake")
    if cmake is None:
        reporter.event(
            "cmake",
            "failed",
            message="cmake was not found on PATH",
            level="summary",
        )
        raise RuntimeError(
            "cmake is required to build the native module but was not found "
            "on PATH. Install it (for example with apt, pip, or choco) and retry."
        )

    build_dir.mkdir(parents=True, exist_ok=True)

    # pybind11 必须找到将要加载该扩展的解释器，其 ABI 需要匹配。
    # 依赖 CMake 碰巧找到的 Python，在 uv/venv 环境中并不安全，
    # 否则 configure 可能绑定到系统 Python。
    configure_cmd = [
        cmake,
        "-S",
        str(source_dir),
        "-B",
        str(build_dir),
        f"-DCMAKE_BUILD_TYPE={config.build_type}",
        f"-DPython_EXECUTABLE={sys.executable}",
    ]

    if config.build.generator is not None:
        configure_cmd.extend(["-G", config.build.generator])
    configure_cmd.extend(
        f"-D{key}={value}"
        for key, value in sorted(_native_cmake_defines(config.build).items())
    )

    # Ninja/Make generators reject Visual Studio's architecture switch.
    generator = config.build.generator or os.environ.get("CMAKE_GENERATOR")
    if (
        platform.system() == "Windows"
        and (generator is None or generator.startswith("Visual Studio"))
        and struct.calcsize("P") * 8 == 64
    ):
        configure_cmd.extend(["-A", "x64"])

    build_cmd = [cmake, "--build", str(build_dir), "--config", config.build_type]
    if context.parallel_jobs is not None:
        build_cmd.extend(["--parallel", str(context.parallel_jobs)])
    if context.build_verbose:
        build_cmd.append("--verbose")
    commands = (
        ("configure", configure_cmd, configure_log),
        ("build", build_cmd, build_log),
    )
    for stage, command, log_path in commands:
        reporter.event(
            f"cmake_{stage}",
            "started",
            details={"command": " ".join(command)},
            level="debug",
        )
        started = perf_counter()
        log_path = _filesystem_path(log_path)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("w", encoding="utf-8") as output:
            if context.stream_output or reporter.verbosity == "debug":
                process = subprocess.Popen(
                    command,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    text=True,
                )
                assert process.stdout is not None
                for line in process.stdout:
                    output.write(line)
                    output.flush()
                    if context.stream_output:
                        print(line, end="", flush=True)
                    else:
                        reporter.debug_output(line)
                return_code = process.wait()
            else:
                result = subprocess.run(
                    command,
                    check=False,
                    stdout=output,
                    stderr=subprocess.STDOUT,
                    text=True,
                )
                return_code = result.returncode
        elapsed = perf_counter() - started
        if return_code != 0:
            tail = "\n".join(
                log_path.read_text(encoding="utf-8", errors="replace").splitlines()[
                    -20:
                ]
            )
            reporter.event(
                f"cmake_{stage}",
                "failed",
                elapsed_seconds=elapsed,
                message=f"log={log_path}\n{tail}",
                level="summary",
                # 默认 verbosity 是 "quiet"，且日志目录位于随后会被清理的
                # 临时目录中；失败原因必须无条件可见，否则用户与 CI 都只能
                # 看到一句退出码。
                always=True,
            )
            error = subprocess.CalledProcessError(return_code, command)
            error.add_note(
                f"FlyRuler stage=cmake_{stage}; log={_normalized_path(log_path)}"
            )
            raise error
        reporter.event(
            f"cmake_{stage}",
            "completed",
            elapsed_seconds=elapsed,
            details={"log": str(log_path)},
            level="detailed",
        )

    # 多配置生成器通常把扩展放在 build_dir 之下；
    # 单配置生成器则可能采用模板中显式的输出路径。
    # 因此只在确定位置查找，而不是递归接受上一次构建残留的无关扩展。
    # 多配置生成器仍可能插入一层配置子目录（Release/ 等），
    # 因此对两个目录各多查一层配置目录，深度依然受限。
    ext = ".pyd" if platform.system() == "Windows" else ".so"
    pattern = f"_fly_ruler_native_*{ext}"
    candidates = sorted(build_dir.glob(pattern))
    if not candidates:
        candidates = sorted(build_dir.glob(f"*/{pattern}"))
    if not candidates:
        candidates = sorted(source_dir.glob(pattern))
    if not candidates:
        candidates = sorted(source_dir.glob(f"*/{pattern}"))

    if not candidates:
        raise RuntimeError(
            "CMake build completed but no native extension module was found."
        )

    # 模块名包含内容键。出现多个候选只可能来自残留的本地输出，
    # 因此这里采用稳定的排序顺序即可。
    return candidates[-1]
