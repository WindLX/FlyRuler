"""Public descriptions of compiled files and generated runtime functions.

The compiler owns an in-memory :class:`CompiledModel`, while the internal
artifact store owns durable files.  :class:`Artifact` is the deliberately small
boundary between them: it is an immutable, already validated snapshot of one
manifest and its dependency graph.  Runtime and user code can therefore locate
files without knowing the cache directory layout or parsing JSON themselves.

Artifact objects never publish, repair, or lazily discover files.  Those
operations belong to ``artifact_store`` so checksum validation and dependency
cycle detection have exactly one implementation.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import (
    TYPE_CHECKING,
    Any,
    Generic,
    Literal,
    Protocol,
    TypedDict,
    TypeVar,
)

ArrayT = TypeVar("ArrayT")
ArrayCovT = TypeVar("ArrayCovT", covariant=True)
type ArtifactKind = Literal["system", "plan", "backend", "native", "project"]
type ArtifactCachePolicy = Literal["reuse", "rebuild", "readonly", "off"]

if TYPE_CHECKING:
    from .runtime.backend import RuntimeInput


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
    """Immutable view of a validated manifest and all of its dependencies.

    ``files`` contains the union of this artifact's files and the files exposed
    by its dependencies.  The store rejects duplicate roles while loading, so
    ``file(ArtifactFile.COMPILED_PLAN)`` is unambiguous even when called on a
    backend or native artifact.  ``dependencies`` retains the named graph for
    callers that need provenance rather than a file.
    """

    kind: ArtifactKind
    key: str
    path: Path
    cache_hit: bool
    files: Mapping[ArtifactFile, Path]
    dependencies: Mapping[str, Artifact]
    metadata: Mapping[str, object]

    def __post_init__(self) -> None:
        object.__setattr__(self, "files", MappingProxyType(dict(self.files)))
        object.__setattr__(
            self, "dependencies", MappingProxyType(dict(self.dependencies))
        )
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))

    @property
    def manifest_path(self) -> Path:
        """Path to the manifest that produced this validated description."""
        return self.path / "manifest.json"

    def file(self, role: ArtifactFile) -> Path:
        """Return the unique file assigned to *role* in the dependency graph."""
        try:
            return self.files[role]
        except KeyError as error:
            raise KeyError(
                f"FlyRuler {self.kind} artifact {self.key!r} has no {role.value!r} file"
            ) from error

    def dependency(self, kind: str) -> Artifact:
        """Return the unique direct or transitive dependency of ``kind``.

        Manifest dependency names describe edges (for example ``backend``),
        while ``Artifact.kind`` describes the node.  Searching by node kind
        keeps the public query stable when an intermediate artifact gains a
        differently named edge.
        """
        matches: dict[tuple[str, str], Artifact] = {}
        pending = list(self.dependencies.values())
        while pending:
            artifact = pending.pop()
            if artifact.kind == kind:
                matches[(artifact.kind, artifact.key)] = artifact
            pending.extend(artifact.dependencies.values())
        if not matches:
            raise KeyError(
                f"FlyRuler {self.kind} artifact {self.key!r} has no {kind!r} dependency"
            )
        if len(matches) != 1:
            keys = ", ".join(sorted(key for _artifact_kind, key in matches))
            raise ValueError(
                f"FlyRuler {self.kind} artifact {self.key!r} has ambiguous "
                f"{kind!r} dependencies: {keys}"
            )
        return next(iter(matches.values()))


class StepFn(Protocol[ArrayT]):
    """Generated single-step function, including its public keyword names."""

    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> tuple[ArrayT, ArrayT, ArrayT, ArrayT]: ...


class DiscreteFn(Protocol[ArrayT]):
    """Generated single-step discrete function with public keyword names."""

    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> tuple[ArrayT, ArrayT, ArrayT, ArrayT]: ...


class ConstrainFn(Protocol[ArrayT]):
    """Generated constraint function, including its public keyword names."""

    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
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


type ResourceMap = dict[str, ResourceSpec]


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
    n_e: int = 0
