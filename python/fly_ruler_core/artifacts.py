"""Shared generated-model artifacts.

This module sits between ``codegen`` and ``runtime`` so neither layer needs to
import the other for function signatures or generated module containers.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import Any, Generic, Literal, Protocol, TypeAlias, TypedDict, TypeVar

ArrayT = TypeVar("ArrayT")
ArrayCovT = TypeVar("ArrayCovT", covariant=True)
ArtifactKind = Literal["system", "plan", "backend", "native", "project"]


class ArtifactFile(StrEnum):
    """Stable roles for files published by the artifact store."""

    SYSTEM_IR = "system_ir"
    ASSETS = "assets"
    COMPILED_PLAN = "compiled_plan"
    PLAN_SUMMARY = "plan_summary"
    BACKEND_SOURCE = "backend_source"
    LAYOUT = "layout"
    CONTINUOUS_FUNCTION = "continuous_function"
    DISCRETE_FUNCTION = "discrete_function"
    CONSTRAIN_FUNCTION = "constrain_function"
    NATIVE_MODULE = "native_module"
    GENERATED_C_SOURCE = "generated_c_source"
    GENERATED_C_HEADER = "generated_c_header"
    WRAPPER_SOURCE = "wrapper_source"
    CMAKE_PROJECT = "cmake_project"
    MODEL_INFO = "model_info"
    README = "readme"
    CONFIGURE_LOG = "configure_log"
    BUILD_LOG = "build_log"


@dataclass(frozen=True)
class Artifact:
    """Identity and location of a persistent compilation artifact."""

    kind: ArtifactKind
    key: str
    path: Path
    system_path: Path
    manifest_path: Path
    cache_hit: bool
    files: Mapping[ArtifactFile, Path]

    def __post_init__(self) -> None:
        object.__setattr__(self, "files", MappingProxyType(dict(self.files)))


class StepFn(Protocol[ArrayT]):
    """Generated single-step function, including its public keyword names."""

    def __call__(
        self,
        t0: Any,
        x0: ArrayT,
        xd0: ArrayT,
        u: ArrayT,
        p: ArrayT,
    ) -> tuple[ArrayT, ArrayT, ArrayT, ArrayT]: ...


class DiscreteFn(Protocol[ArrayT]):
    """Generated single-step discrete function with public keyword names."""

    def __call__(
        self,
        t0: Any,
        x0: ArrayT,
        xd0: ArrayT,
        u: ArrayT,
        p: ArrayT,
    ) -> tuple[ArrayT, ArrayT, ArrayT, ArrayT]: ...


class ConstrainFn(Protocol[ArrayT]):
    """Generated constraint function, including its public keyword names."""

    def __call__(
        self,
        t0: Any,
        x0: ArrayT,
        xd0: ArrayT,
        u: ArrayT,
        p: ArrayT,
    ) -> ArrayT: ...


class DefaultPFn(Protocol[ArrayCovT]):
    """Generated default parameter function, including its public keyword names."""

    def __call__(self) -> ArrayCovT: ...


class ResourceSpec(TypedDict, total=False):
    """Python-side resource data carried alongside the Rust IR.

    Rust stores only ``path``, ``name`` and ``kind`` metadata.  The full
    lookup data lives here and is baked into generated code by codegen.
    """

    kind: str
    path: str
    name: str
    grid_points: list[Any]
    values: Any
    method: str
    n_out: int
    output_shape: tuple[int, ...]


ResourceMap: TypeAlias = dict[str, ResourceSpec]


@dataclass
class GeneratedModule(Generic[ArrayT]):
    """Container for code-generated functions and metadata."""

    source_code: str
    continuous_fn: StepFn[ArrayT]
    discrete_fn: DiscreteFn[ArrayT] | None = None
    constrain_fn: ConstrainFn[ArrayT] | None = None
    default_p_fn: DefaultPFn[ArrayT] | None = None

    n_x: int = 0
    n_xdot: int = 0
    n_xd: int = 0
    n_p: int = 0
    n_u: int = 0
    n_y: int = 0
