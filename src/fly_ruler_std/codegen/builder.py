"""
CMake builder for generated native code.

Wraps cmake configure + build to produce a loadable Python extension
from the sources emitted by :func:`generator.generate_native_code`.
"""

from __future__ import annotations

import platform
import shutil
import subprocess
import sys
from pathlib import Path

from .config import CodegenConfig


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
    config: CodegenConfig,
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

    if config.clean_build and build_dir.exists():
        shutil.rmtree(build_dir)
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

    subprocess.run(configure_cmd, check=True)
    subprocess.run(
        [cmake, "--build", str(build_dir), "--config", config.build_type],
        check=True,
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
