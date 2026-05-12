"""
CMake builder for generated native code.

Wraps cmake configure + build to produce a loadable Python extension
from the sources emitted by :func:`generator.generate_native_code`.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

from .config import CodegenConfig


def _ensure_cmake() -> str:
    """Locate cmake executable, raising a clear error if absent."""
    cmake = shutil.which("cmake")
    if cmake is None:
        raise RuntimeError(
            "cmake is required to build the native module but was not found "
            "on PATH. Install it (e.g.  apt install cmake  or  pip install cmake) "
            "and try again."
        )
    return cmake


def build_native_module(
    source_dir: Path,
    build_dir: Path,
    config: CodegenConfig,
) -> Path:
    """Configure and build the native extension module.

    Args:
        source_dir: Directory containing ``CMakeLists.txt`` and generated sources.
        build_dir: CMake build directory.
        config: Build configuration.

    Returns:
        Path to the compiled shared library (``.so`` / ``.pyd``).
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
    ]

    subprocess.run(configure_cmd, check=True)
    subprocess.run(
        [cmake, "--build", str(build_dir), "--config", config.build_type],
        check=True,
    )

    # Search for the produced extension module
    # First try the module name from CMakeLists.txt
    candidates = sorted(build_dir.glob("_fly_ruler_native_*.so"))
    if not candidates:
        candidates = sorted(build_dir.glob("_fly_ruler_native_*.pyd"))
    if not candidates:
        # Fallback: look in output_dir if CMake placed it there
        output_dir = source_dir
        candidates = sorted(output_dir.glob("_fly_ruler_native_*.so"))
        if not candidates:
            candidates = sorted(output_dir.glob("_fly_ruler_native_*.pyd"))

    if not candidates:
        raise RuntimeError(
            "CMake build completed but no native extension module was found."
        )

    # Return the newest candidate (in case of multiple build artifacts)
    return candidates[-1]
