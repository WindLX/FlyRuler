"""Target-specific configuration for CasADi second-stage compilation.

The specs intentionally do not inherit from a common dataclass. Native Python,
standalone C++, and PX4 modules have different valid options; separate types
make invalid combinations impossible instead of storing unused optional fields.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from ...artifacts import ArtifactCachePolicy
from ...progress import CompilationVerbosity

type NativeBuildType = Literal["Debug", "Release", "RelWithDebInfo", "MinSizeRel"]


@dataclass(frozen=True)
class NativeCodegenSpec:
    """Options that change the compiled pybind11 module and its cache key.

    ``batch_size`` selects the scalar or batched wrapper ABI. ``num_threads``
    only controls the generated batched loop; a scalar module never enables
    OpenMP. ``cache_policy`` applies to this second compilation stage and is
    independent from the policy that produced the CasADi backend artifact.
    """

    target: Literal["native_python"] = field(default="native_python", init=False)
    batch_size: int = 1
    num_threads: int | None = None
    build_type: NativeBuildType = "Release"
    cache_policy: ArtifactCachePolicy = "reuse"
    verbosity: CompilationVerbosity = "quiet"
    color: bool = True

    def __post_init__(self) -> None:
        """Reject invalid native ABIs before artifact key construction.

        A batch size changes the generated wrapper shape, while the thread
        count changes its OpenMP execution policy; both are therefore positive
        compile-time values rather than runtime tuning knobs. Literal typing
        catches invalid cache/build values statically, and these checks retain
        the same guarantee for untyped Python callers.
        """
        if self.batch_size < 1:
            raise ValueError("NativeCodegenSpec.batch_size must be at least 1.")
        if self.num_threads is not None and self.num_threads < 1:
            raise ValueError("NativeCodegenSpec.num_threads must be at least 1.")
        if self.build_type not in ("Debug", "Release", "RelWithDebInfo", "MinSizeRel"):
            raise ValueError(f"Unsupported native build type: {self.build_type!r}")
        if self.cache_policy not in ("reuse", "rebuild", "readonly", "off"):
            raise ValueError(f"Unsupported cache policy: {self.cache_policy!r}")
        if not isinstance(self.color, bool):
            raise TypeError("NativeCodegenSpec.color must be a bool.")


@dataclass(frozen=True)
class CppProjectCodegenSpec:
    """Export options for a portable, user-editable CMake source project."""

    target: Literal["cpp_project"] = field(default="cpp_project", init=False)
    output_dir: Path
    project_name: str = "flyruler_model"
    verbosity: CompilationVerbosity = "quiet"
    color: bool = True


@dataclass(frozen=True)
class Px4ModuleCodegenSpec:
    """Export options for a PX4 out-of-tree external module source project."""

    target: Literal["px4_module"] = field(default="px4_module", init=False)
    output_dir: Path
    project_name: str = "flyruler_model"
    module_name: str = "flyruler_model"
    verbosity: CompilationVerbosity = "quiet"
    color: bool = True


type CodegenSpec = NativeCodegenSpec | CppProjectCodegenSpec | Px4ModuleCodegenSpec
