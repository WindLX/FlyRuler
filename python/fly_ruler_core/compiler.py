"""Compile SystemIR into executable backend models and restore backend artifacts.

Compilation has three durable stages with deliberately separate ownership::

    PyIrBuilder --Rust--> PyCompiledPlan --Python lowering--> GeneratedModule
         |                       |                              |
       system                  plan                           backend

``Compiler`` owns this state machine and cache-policy decisions.  It does not
parse manifests, calculate checksums, or infer dependency paths; the internal
artifact store returns a fully validated :class:`Artifact`.  Conversely, the
store never invokes Rust or a backend.  This boundary keeps persistent I/O out
of numerical generation while allowing a warm compile to skip both stages.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Generic, TypeVar, cast

from ._core import PyCompiledPlan, PyCompiler, PyIrBuilder
from .artifact_store import (
    BackendArtifactSpec,
    _ArtifactStore,
)
from .artifacts import ArtifactCachePolicy, ArtifactFile, GeneratedModule
from .backend_spec import Backend
from .basic import SO3Integrator
from .payloads import PAYLOADS
from .runtime import CompiledModel
from .runtime.model import render_layout_markdown

ArrayT = TypeVar("ArrayT")


def _default_backend() -> Backend[Any]:
    # Kept lazy so importing fly_ruler_core does not initialize optional JAX or
    # CasADi packages merely to construct the default CompilerSpec.
    from . import backends

    return backends.numpy


@dataclass
class CompilerSpec(Generic[ArrayT]):
    """Backend-independent settings for the SystemIR compilation stage."""

    backend: Backend[ArrayT] = field(default_factory=_default_backend)
    integrator: str | None = None
    so3_integrator: SO3Integrator = "rkmk"
    dt: float = 0.01
    artifact_dir: Path = field(default_factory=lambda: Path("build/flyruler"))
    cache_policy: ArtifactCachePolicy = "reuse"


class Compiler(Generic[ArrayT]):
    """Compile one Rust-owned builder into a path-keyed runtime model."""

    def __init__(self, spec: CompilerSpec[ArrayT] | None = None):
        self.spec: CompilerSpec[ArrayT] = spec or CompilerSpec()
        if not isinstance(self.spec.backend, Backend):
            raise TypeError(
                "CompilerSpec.backend must be a backend object such as "
                "fr.backends.numpy, fr.backends.casadi, or fr.backends.jax."
            )
        if self.spec.so3_integrator not in ("rkmk", "projected"):
            raise ValueError(
                "CompilerSpec.so3_integrator must be 'rkmk' or 'projected', "
                f"got {self.spec.so3_integrator!r}."
            )
        if self.spec.cache_policy not in ("reuse", "rebuild", "readonly", "off"):
            raise ValueError(
                "CompilerSpec.cache_policy must be 'reuse', 'rebuild', "
                f"'readonly', or 'off', got {self.spec.cache_policy!r}."
            )

    def compile(self, source: PyIrBuilder) -> CompiledModel[ArrayT]:
        """Compile *source*, or restore the exact matching backend artifact."""
        integrator = self.spec.integrator or "euler"
        if self.spec.cache_policy == "off":
            plan = PyCompiler.compile_from_builder(source)
            if plan.has_errors:
                raise ValueError(self._format_compiler_diagnostics(plan))
            module = cast(
                GeneratedModule[ArrayT],
                self.spec.backend.create_codegen().compile(
                    plan,
                    dt=self.spec.dt,
                    integrator=integrator,
                    so3_integrator=self.spec.so3_integrator,
                ),
            )
            return CompiledModel(module, plan, self.spec.backend, self.spec.dt)

        # The content keys can be derived from declaration metadata and payload
        # checksums, before Rust sees the model.  A complete backend hit thus
        # avoids Rust compilation and Python structural lowering entirely.
        store = _ArtifactStore(self.spec.artifact_dir)
        artifact_spec = BackendArtifactSpec(
            self.spec.backend.name,
            self.spec.dt,
            integrator,
            self.spec.so3_integrator,
        )
        location = store.locate_backend(source, artifact_spec)
        if (
            self.spec.cache_policy in ("reuse", "readonly")
            and location.manifest_path.is_file()
        ):
            return cast(
                CompiledModel[ArrayT],
                self.load_artifact(
                    location.manifest_path,
                    backend=cast(Backend[object], self.spec.backend),
                ),
            )
        if self.spec.cache_policy == "readonly":
            raise FileNotFoundError(
                f"FlyRuler readonly artifact cache miss: {location.manifest_path}"
            )

        # The plan-key lock covers plan and backend publication.  Another
        # process rechecks the backend manifest after acquiring it, so only one
        # process performs an expensive cold lowering.
        with store.lock(location.lock_path):
            if self.spec.cache_policy == "reuse" and location.manifest_path.is_file():
                return cast(
                    CompiledModel[ArrayT],
                    self.load_artifact(
                        location.manifest_path,
                        backend=cast(Backend[object], self.spec.backend),
                    ),
                )
            cached_plan = (
                store.load_plan(location) if self.spec.cache_policy == "reuse" else None
            )
            if cached_plan is None:
                plan = PyCompiler.compile_from_builder(source)
                if plan.has_errors:
                    raise ValueError(self._format_compiler_diagnostics(plan))
            else:
                plan = cached_plan

            module = cast(
                GeneratedModule[ArrayT],
                self.spec.backend.create_codegen().compile(
                    plan,
                    dt=self.spec.dt,
                    integrator=integrator,
                    so3_integrator=self.spec.so3_integrator,
                ),
            )
            model = CompiledModel(module, plan, self.spec.backend, self.spec.dt)
            layout_path = (
                location.backend_dir / f"generated_{self.spec.backend.name}_layout.md"
            )
            store.write_bytes(
                layout_path, render_layout_markdown(model).encode("utf-8")
            )
            if self.spec.backend.name == "casadi":
                from .codegen.casadi.functions import persist_casadi_functions

                persist_casadi_functions(
                    cast(CompiledModel[Any], model), location.backend_dir
                )
            model.artifact = store.publish_backend(
                source=source,
                plan=plan,
                plan_bytes=bytes(plan.to_artifact_bytes()),
                module=cast(GeneratedModule[object], module),
                location=location,
                spec=artifact_spec,
            )
            return model

    @staticmethod
    def load_artifact(
        path: str | Path,
        *,
        backend: Backend[object] | None = None,
    ) -> CompiledModel[object]:
        """Restore a backend model from a recursively validated artifact."""
        artifact = _ArtifactStore(Path(path).resolve().parent).open(
            path, expected_kind="backend"
        )
        backend_name = artifact.metadata.get("backend")
        if not isinstance(backend_name, str):
            raise ValueError(f"Backend artifact has no backend metadata: {path}")
        if backend is None:
            from . import backends

            known: dict[str, Backend[object]] = {
                "numpy": cast(Backend[object], backends.numpy),
                "casadi": cast(Backend[object], backends.casadi),
                "jax": cast(Backend[object], backends.jax),
            }
            if backend_name not in known:
                raise ValueError(
                    f"Artifact uses custom backend {backend_name!r}; pass its "
                    "Backend object to Compiler.load_artifact(..., backend=...)."
                )
            backend = known[backend_name]
        if backend.name != backend_name:
            raise ValueError(
                f"Artifact backend is {backend_name!r}, got {backend.name!r}."
            )

        # Storage and payload ownership are restored before source execution.
        # The generated module then observes the same defaults/resources as the
        # cold compile, even in a fresh Python process.
        plan = PyCompiledPlan.from_artifact_bytes(
            artifact.file(ArtifactFile.COMPILED_PLAN).read_bytes()
        )
        if ArtifactFile.ASSETS in artifact.files:
            PAYLOADS.load(artifact.file(ArtifactFile.ASSETS))
        source_code = artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
            encoding="utf-8"
        )
        module = backend.create_codegen().restore(plan, source_code)
        dt = artifact.metadata.get("dt")
        if not isinstance(dt, int | float):
            raise ValueError(f"Backend artifact has no numeric dt metadata: {path}")
        return CompiledModel(module, plan, backend, float(dt), artifact)

    @staticmethod
    def _format_compiler_diagnostics(plan: PyCompiledPlan) -> str:
        diagnostics = [diag for diag in plan.diagnostics_list if diag.level == "error"]
        if not diagnostics:
            return "FlyRuler compilation failed with unknown diagnostics."
        lines = ["FlyRuler compilation failed:"]
        for index, diag in enumerate(diagnostics, start=1):
            lines.extend(("", f"error[{index}]: {diag.message}"))
            if diag.code:
                lines.append(f"  code: {diag.code}")
            if diag.location:
                lines.append(f"  location: {diag.location}")
            if diag.help:
                lines.append(f"  help: {diag.help}")
        return "\n".join(lines)
