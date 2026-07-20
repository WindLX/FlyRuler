"""
CMake builder for generated native code.

Wraps cmake configure + build to produce a loadable Python extension
from the sources emitted by :func:`generator.generate_native_code`.
"""

from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path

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


def _ensure_cmake() -> str:
    """Locate cmake executable, raising a clear error if absent."""
    cmake = shutil.which("cmake")
    if cmake is None:
        raise RuntimeError(
            "cmake is required to build the native module but was not found "
            "on PATH. Install it (e.g.  apt install cmake  or  pip install cmake  "
            "or  choco install cmake) and try again."
        )
    return cmake


def _get_extension_suffix() -> str:
    """Return the platform-native Python extension suffix.

    * Linux / macOS -> ``.so``
    * Windows -> ``.pyd``
    """
    if platform.system() == "Windows":
        return ".pyd"
    return ".so"


def _python_cmake_args() -> list[str]:
    """Return CMake arguments that bind pybind11 to this Python interpreter."""
    return [f"-DPython_EXECUTABLE={sys.executable}"]


def build_native_module(
    source_dir: Path,
    build_dir: Path,
    config: NativeCodegenSpec,
    *,
    configure_log: Path | None = None,
    build_log: Path | None = None,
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
    cmake = _ensure_cmake()

    build_dir.mkdir(parents=True, exist_ok=True)

    configure_cmd = [
        cmake,
        "-S",
        str(source_dir),
        "-B",
        str(build_dir),
        f"-DCMAKE_BUILD_TYPE={config.build_type}",
        *_python_cmake_args(),
    ]

    # On Windows with MSVC, ensure we use the correct architecture matching Python.
    if platform.system() == "Windows":
        import struct

        if struct.calcsize("P") * 8 == 64:
            configure_cmd.extend(["-A", "x64"])

    configure_log = configure_log or source_dir / "configure.log"
    build_log = build_log or source_dir / "build.log"
    configure_log.parent.mkdir(parents=True, exist_ok=True)
    with configure_log.open("w", encoding="utf-8") as output:
        subprocess.run(
            configure_cmd,
            check=True,
            stdout=output,
            stderr=subprocess.STDOUT,
            text=True,
        )
    with build_log.open("w", encoding="utf-8") as output:
        subprocess.run(
            [cmake, "--build", str(build_dir), "--config", config.build_type],
            check=True,
            stdout=output,
            stderr=subprocess.STDOUT,
            text=True,
        )

    # Search for the produced extension module
    ext = _get_extension_suffix()
    candidates = sorted(build_dir.glob(f"_fly_ruler_native_*{ext}"))
    if not candidates:
        # Fallback: look in output_dir if CMake placed it there
        output_dir = source_dir
        candidates = sorted(output_dir.glob(f"_fly_ruler_native_*{ext}"))

    if not candidates:
        raise RuntimeError(
            "CMake build completed but no native extension module was found."
        )

    # Return the newest candidate (in case of multiple build artifacts)
    return candidates[-1]
