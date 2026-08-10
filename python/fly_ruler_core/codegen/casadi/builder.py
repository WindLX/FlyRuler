"""Configure and build the generated native Python extension.

Artifact locking, cache policy, manifests, and failure retention intentionally
live in :mod:`fly_ruler_core.artifact_store`; this module owns only the CMake
process boundary and returns the produced shared library.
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
from .spec import NativeCodegenSpec


def native_toolchain_info() -> dict[str, str]:
    """Describe the CMake and C++ toolchain used by a native artifact."""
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
    config: NativeCodegenSpec,
    *,
    configure_log: Path | None = None,
    build_log: Path | None = None,
    reporter: _CompilationReporter | None = None,
) -> Path:
    """Configure and build the native extension module.

    Supports Linux, macOS and Windows (MSVC / MinGW).

    Args:
        source_dir: Directory containing ``CMakeLists.txt`` and generated sources.
        build_dir: CMake build directory.
        config: Build configuration.

    Returns:
        Path to the compiled shared library (``.so`` / ``.pyd`` / ``.dll``).
    """
    reporter = reporter or _CompilationReporter(
        "codegen", "native", "native_python", config.verbosity, config.color
    )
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

    # pybind11 must discover the interpreter whose ABI will load the extension.
    # Relying on whichever Python CMake happens to find is unsafe in uv/venv
    # environments because configure may otherwise bind to the system Python.
    configure_cmd = [
        cmake,
        "-S",
        str(source_dir),
        "-B",
        str(build_dir),
        f"-DCMAKE_BUILD_TYPE={config.build_type}",
        f"-DPython_EXECUTABLE={sys.executable}",
    ]

    # On Windows with MSVC, ensure we use the correct architecture matching Python.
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
            )
            raise subprocess.CalledProcessError(return_code, command)
        reporter.event(
            f"cmake_{stage}",
            "completed",
            elapsed_seconds=elapsed,
            details={"log": str(log_path)},
            level="detailed",
        )

    # Multi-config generators normally place the extension below build_dir;
    # single-config generators may honor the template's explicit output path.
    # Search both deterministic locations instead of recursively accepting an
    # unrelated extension left by a previous build.
    ext = ".pyd" if platform.system() == "Windows" else ".so"
    candidates = sorted(build_dir.glob(f"_fly_ruler_native_*{ext}"))
    if not candidates:
        candidates = sorted(source_dir.glob(f"_fly_ruler_native_*{ext}"))

    if not candidates:
        raise RuntimeError(
            "CMake build completed but no native extension module was found."
        )

    # Module names contain the content key. Multiple candidates can only come
    # from stale local output, so the stable sorted order is sufficient here.
    return candidates[-1]
