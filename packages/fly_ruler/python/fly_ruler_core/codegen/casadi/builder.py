"""配置并构建生成的 native Python 扩展。

artifact 加锁、缓存策略、manifest 与失败保留刻意留在
`fly_ruler_core.artifact_store`；本模块只负责 CMake 进程边界，并返回构建出的
共享库。
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path
from time import perf_counter

from ...progress import _CompilationReporter
from ...targets import NativeBatchTarget, NativeTarget


def native_toolchain_info() -> dict[str, str]:
    """描述 native artifact 使用的 CMake 与 C++ 工具链。

    Returns:
        含 `"cmake"` 与 `"cxx"` 两项的映射。每项是工具链可执行文件的绝对
        路径加首行版本信息；未找到对应工具时取值为 `"missing"`。
    """
    cmake = shutil.which("cmake")
    cmake_info = "missing"
    if cmake is not None:
        result = subprocess.run(
            [cmake, "--version"], check=True, capture_output=True, text=True
        )
        cmake_info = f"{Path(cmake).resolve()}\n{result.stdout.splitlines()[0]}"
    requested = os.environ.get("CXX")
    candidates = (requested,) if requested else ("c++", "g++", "clang++", "cl")
    compiler = next((shutil.which(name) for name in candidates if name), None)
    compiler_info = "missing"
    if compiler is not None:
        result = subprocess.run(
            [compiler, "--version"], check=True, capture_output=True, text=True
        )
        lines = (result.stdout + result.stderr).splitlines()
        compiler_info = (
            f"{Path(compiler).resolve()}\n{lines[0] if lines else 'unknown'}"
        )
    return {"cmake": cmake_info, "cxx": compiler_info}


def build_native_module(
    source_dir: Path,
    build_dir: Path,
    config: NativeTarget | NativeBatchTarget,
    *,
    configure_log: Path | None = None,
    build_log: Path | None = None,
    reporter: _CompilationReporter,
) -> Path:
    """配置并构建 native 扩展模块。

    支持 Linux、macOS 与 Windows（MSVC / MinGW）。

    Args:
        source_dir: 含 `CMakeLists.txt` 与生成源码的目录。
        build_dir: CMake 构建目录，不存在时创建。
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

    # 在 Windows 上使用 MSVC 时，确保架构与 Python 匹配。
    if platform.system() == "Windows":
        import struct

        if struct.calcsize("P") * 8 == 64:
            configure_cmd.extend(["-A", "x64"])

    configure_log = configure_log or source_dir / "configure.log"
    build_log = build_log or source_dir / "build.log"
    commands = (
        ("configure", configure_cmd, configure_log),
        (
            "build",
            [cmake, "--build", str(build_dir), "--config", config.build_type],
            build_log,
        ),
    )
    for stage, command, log_path in commands:
        reporter.event(
            f"cmake_{stage}",
            "started",
            details={"command": " ".join(command)},
            level="debug",
        )
        started = perf_counter()
        log_path.parent.mkdir(parents=True, exist_ok=True)
        with log_path.open("w", encoding="utf-8") as output:
            if reporter.verbosity == "debug":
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
            raise subprocess.CalledProcessError(return_code, command)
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
