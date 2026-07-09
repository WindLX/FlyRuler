"""
Codegen configuration for FlyRuler native code generation.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

CodegenTarget = Literal["native_python", "cpp_project", "px4_module"]


@dataclass
class CodegenConfig:
    """Configuration for native code generation from a CompiledModel.

    Attributes:
        vectorize: Whether to enable OpenMP-based batch execution.
        batch_size: Number of samples to process in parallel per call.
            Only effective when ``vectorize`` is ``True``.
        num_threads: Number of OpenMP threads. ``None`` means use
            ``omp_get_max_threads()``.
        build_type: CMake build type, e.g. ``"Release"`` or ``"Debug"``.
        clean_build: If ``True``, remove the build directory before configuring.
        cache_dir: Directory for caching compiled native modules.
            ``None`` defaults to ``~/.cache/fly_ruler_codegen``.
    """

    target: CodegenTarget = "native_python"
    output_dir: Path | None = None
    project_name: str | None = None
    module_name: str | None = None
    vectorize: bool = False
    batch_size: int = 1
    num_threads: int | None = None
    build_type: str = "Release"
    clean_build: bool = False
    cache_dir: Path | None = None

    @property
    def cache_dir_path(self) -> Path:
        """Resolved cache directory.

        Returns the user-provided ``cache_dir`` if set, otherwise the
        default ``~/.cache/fly_ruler_codegen``.  The directory is created
        on first access.
        """
        if self.cache_dir is not None:
            self.cache_dir.mkdir(parents=True, exist_ok=True)
            return self.cache_dir
        default = Path.home() / ".cache" / "fly_ruler_codegen"
        default.mkdir(parents=True, exist_ok=True)
        return default
