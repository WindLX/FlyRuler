"""FlyRuler compiler entry point and persistent artifact recovery."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Generic, TypeVar, cast

from ._core import PyCompiledPlan, PyCompiler, PyIrBuilder
from .artifact_store import (
    ArtifactCachePolicy,
    ArtifactStore,
    BackendArtifactSpec,
    artifact_file,
    read_artifact_manifest,
    read_backend_manifest,
)
from .artifacts import ArtifactFile, GeneratedModule
from .backend_spec import Backend
from .basic import SO3Integrator
from .payloads import load_payload_npz
from .runtime import CompiledModel
from .runtime.model import render_layout_markdown

ArrayT = TypeVar("ArrayT")


def _default_backend() -> Backend[Any]:
    from . import backends

    return backends.numpy


@dataclass
class CompilerSpec(Generic[ArrayT]):
    """Compilation and persistent artifact settings."""

    backend: Backend[ArrayT] = field(default_factory=_default_backend)
    integrator: str | None = None
    so3_integrator: SO3Integrator = "rkmk"
    dt: float = 0.01
    artifact_dir: Path = field(default_factory=lambda: Path("build/flyruler"))
    cache_policy: ArtifactCachePolicy = "reuse"


class Compiler(Generic[ArrayT]):
    """Compile a Rust-owned ``PyIrBuilder`` into a typed ``CompiledModel``."""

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
        """Compile *source*, reusing a matching backend artifact when available."""
        integrator = self.spec.integrator or "euler"
        if self.spec.cache_policy == "off":
            plan: PyCompiledPlan = PyCompiler.compile_from_builder(source)
            if plan.has_errors:
                raise ValueError(_format_compiler_diagnostics(plan))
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

        artifact_spec = BackendArtifactSpec(
            self.spec.backend.name,
            self.spec.dt,
            integrator,
            self.spec.so3_integrator,
        )
        store = ArtifactStore(self.spec.artifact_dir)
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
        with store.lock(location):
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
                    raise ValueError(_format_compiler_diagnostics(plan))
            else:
                plan = cached_plan
            plan_bytes = bytes(plan.to_artifact_bytes())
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
            location.backend_dir.mkdir(parents=True, exist_ok=True)
            layout_path = (
                location.backend_dir / f"generated_{self.spec.backend.name}_layout.md"
            )
            layout_path.write_text(render_layout_markdown(model), encoding="utf-8")
            if self.spec.backend.name == "casadi":
                from .codegen.casadi_functions import persist_casadi_functions

                persist_casadi_functions(
                    cast(CompiledModel[Any], model), location.backend_dir
                )
            artifact = store.publish_backend(
                source=source,
                plan=plan,
                plan_bytes=plan_bytes,
                module=cast(GeneratedModule[object], module),
                location=location,
                spec=artifact_spec,
            )
        model.artifact = artifact
        return model

    @staticmethod
    def load_artifact(
        path: str | Path,
        *,
        backend: Backend[object] | None = None,
    ) -> CompiledModel[object]:
        """Restore a model from one exact backend artifact manifest."""
        manifest_path, manifest = read_backend_manifest(path)
        backend_name = str(manifest["backend"])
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
        base = manifest_path.parent
        dependencies = cast(dict[str, str], manifest["dependencies"])
        plan_manifest_path, plan_manifest = read_artifact_manifest(
            base / dependencies["plan"], expected_kind="plan"
        )
        plan_path = artifact_file(
            plan_manifest_path, plan_manifest, ArtifactFile.COMPILED_PLAN
        )
        plan = PyCompiledPlan.from_artifact_bytes(plan_path.read_bytes())
        system_manifest_path, system_manifest = read_artifact_manifest(
            base / dependencies["system"], expected_kind="system"
        )
        system_files = cast(dict[str, object], system_manifest["files"])
        if ArtifactFile.ASSETS.value in system_files:
            load_payload_npz(
                artifact_file(
                    system_manifest_path, system_manifest, ArtifactFile.ASSETS
                )
            )
        source_path = artifact_file(
            manifest_path, manifest, ArtifactFile.BACKEND_SOURCE
        )
        source_code = source_path.read_text(encoding="utf-8")
        module = backend.create_codegen().restore(plan, source_code)
        model = CompiledModel(module, plan, backend, float(cast(float, manifest["dt"])))
        system_path = base.parents[2]
        from .artifact_store import BackendArtifactLocation, backend_artifact

        model.artifact = backend_artifact(
            BackendArtifactLocation(
                system_path.parent.parent,
                str(manifest["system_key"]),
                str(manifest["plan_key"]),
                str(manifest["backend_key"]),
                system_path,
                plan_path.parent,
                base,
            ),
            cache_hit=True,
        )
        return model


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
