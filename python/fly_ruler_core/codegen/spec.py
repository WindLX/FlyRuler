"""Typed configuration for CasADi-derived code generation."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, TypeAlias

from ..artifact_store import ArtifactCachePolicy

NativeBuildType = Literal["Debug", "Release", "RelWithDebInfo", "MinSizeRel"]


@dataclass(frozen=True)
class NativeCodegenSpec:
    target: Literal["native_python"] = field(default="native_python", init=False)
    batch_size: int = 1
    num_threads: int | None = None
    build_type: NativeBuildType = "Release"
    cache_policy: ArtifactCachePolicy = "reuse"


@dataclass(frozen=True)
class CppProjectCodegenSpec:
    target: Literal["cpp_project"] = field(default="cpp_project", init=False)
    output_dir: Path
    project_name: str = "flyruler_model"


@dataclass(frozen=True)
class Px4ModuleCodegenSpec:
    target: Literal["px4_module"] = field(default="px4_module", init=False)
    output_dir: Path
    project_name: str = "flyruler_model"
    module_name: str = "flyruler_model"


CodegenSpec: TypeAlias = (
    NativeCodegenSpec | CppProjectCodegenSpec | Px4ModuleCodegenSpec
)
