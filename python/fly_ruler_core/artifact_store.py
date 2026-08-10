"""Internal content-addressed storage for every FlyRuler compilation stage.

The compiler and CasADi second-stage codegen perform different computations,
but durable ownership must not be duplicated between them.  This module is the
single boundary for keys, locks, atomic file publication, manifests, checksum
validation, and dependency loading::

    system -> plan -> backend -> native/project

Every manifest uses schema v2 and contains only ``kind``, ``key``, ``metadata``,
``dependencies`` and ``files`` in addition to the schema version.  Kind-specific
configuration belongs under ``metadata``.  A manifest is written last, so its
existence means all referenced files are complete; cache readers never accept a
partially produced directory.

``_ArtifactStore`` is infrastructure, not public API.  Users receive immutable
``Artifact`` values that have already passed recursive checksum and dependency
validation.
"""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import TypeVar, cast

from filelock import FileLock

from . import _core
from ._core import PyCompiledPlan, PyIrBuilder
from .artifacts import Artifact, ArtifactFile, ArtifactKind, GeneratedModule
from .basic import SO3Integrator
from .payloads import PAYLOADS

SCHEMA_VERSION = 2
PLAN_SCHEMA_VERSION = 4
ArrayT = TypeVar("ArrayT")


@dataclass(frozen=True)
class BackendArtifactSpec:
    backend: str
    dt: float
    integrator: str
    so3_integrator: SO3Integrator


@dataclass(frozen=True)
class BackendArtifactLocation:
    """Content-derived directories for the first three compilation stages."""

    root: Path
    system_key: str
    plan_key: str
    backend_key: str
    system_dir: Path
    plan_dir: Path
    backend_dir: Path

    @property
    def manifest_path(self) -> Path:
        return self.backend_dir / "manifest.json"

    @property
    def lock_path(self) -> Path:
        return self.plan_dir.parent / f".{self.plan_key}.lock"


class _ArtifactStore:
    """Validate and publish immutable artifacts below one cache root.

    The class is intentionally concrete.  Compiler and codegen call the same
    small set of operations rather than subclassing a storage protocol or
    recreating manifest logic in target modules.
    """

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root).resolve()

    def content_key(
        self, value: object, fingerprint_paths: tuple[Path, ...] = ()
    ) -> str:
        """Hash canonical configuration followed by exact implementation files."""
        encoded = json.dumps(
            value,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode()
        digest = hashlib.sha256(encoded)
        for path in sorted(fingerprint_paths):
            digest.update(path.as_posix().encode())
            digest.update(path.read_bytes())
        return digest.hexdigest()

    def lock(self, path: Path) -> FileLock:
        """Return the cross-process lock protecting one content key."""
        path.parent.mkdir(parents=True, exist_ok=True)
        return FileLock(str(path))

    def write_bytes(self, path: Path, data: bytes) -> None:
        """Atomically replace a file without exposing a partial cache entry."""
        path.parent.mkdir(parents=True, exist_ok=True)
        staging = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        staging.write_bytes(data)
        staging.replace(path)

    def write_json(self, path: Path, value: object) -> None:
        self.write_bytes(path, json.dumps(value, indent=2, ensure_ascii=False).encode())

    def system_schema(
        self, source: PyIrBuilder, *, include_exprs: bool
    ) -> dict[str, object]:
        """Return payload-light SystemIR with stable content-key semantics.

        ``expr_id`` is an authoring-session identity allocated by Rust.  It can
        change from ``e1`` to ``e2`` when the same Python model is constructed
        twice, but it does not change expression meaning or topology.  Keeping
        it in the canonical key prevents all expression-bearing models from
        hitting a warm cache.  The recursive copy removes only that explicitly
        non-semantic field; operators, arguments, metadata, paths, and payload
        checksums remain part of the key.
        """
        schema = PAYLOADS.for_json(
            cast(
                dict[str, object], source._artifact_schema(include_exprs=include_exprs)
            ),
            mode="external",
        )

        def without_session_ids(value: object) -> object:
            if isinstance(value, Mapping):
                return {
                    key: without_session_ids(item)
                    for key, item in value.items()
                    if key != "expr_id"
                }
            if isinstance(value, list):
                return [without_session_ids(item) for item in value]
            return value

        return cast(dict[str, object], without_session_ids(schema))

    def publish(
        self,
        path: Path,
        *,
        kind: str,
        key: str,
        metadata: Mapping[str, object],
        dependencies: Mapping[str, Artifact],
        files: Mapping[ArtifactFile, Path],
    ) -> Artifact:
        """Publish schema v2 after validating that every declared file exists."""
        path = path.resolve()
        path.mkdir(parents=True, exist_ok=True)
        file_entries: dict[str, dict[str, object]] = {}
        for role, file_path in files.items():
            resolved = file_path.resolve()
            if not resolved.is_file():
                raise FileNotFoundError(
                    f"Cannot publish missing artifact file {role.value!r}: {resolved}"
                )
            try:
                relative = resolved.relative_to(path)
            except ValueError as error:
                raise ValueError(
                    f"Artifact file {resolved} must be inside {path}"
                ) from error
            data = resolved.read_bytes()
            file_entries[role.value] = {
                "path": relative.as_posix(),
                "size": len(data),
                "checksum": hashlib.sha256(data).hexdigest(),
            }

        manifest = {
            "schema_version": SCHEMA_VERSION,
            "kind": kind,
            "key": key,
            "metadata": dict(metadata),
            "dependencies": {
                name: os.path.relpath(artifact.manifest_path, path)
                for name, artifact in dependencies.items()
            },
            "files": file_entries,
        }
        self.write_json(path / "manifest.json", manifest)
        return self.open(path, expected_kind=kind, cache_hit=False)

    def open(
        self,
        path: str | Path,
        *,
        expected_kind: str | None = None,
        cache_hit: bool = True,
    ) -> Artifact:
        """Recursively load and checksum a complete schema-v2 dependency graph."""
        resolved = Path(path).resolve()
        manifest_path = (
            resolved if resolved.name == "manifest.json" else resolved / "manifest.json"
        )
        loaded: dict[Path, Artifact] = {}
        active: list[Path] = []

        def load_manifest(current: Path) -> Artifact:
            current = current.resolve()
            if current in loaded:
                return loaded[current]
            if current in active:
                cycle = " -> ".join(path.as_posix() for path in (*active, current))
                raise ValueError(f"Artifact dependency cycle detected: {cycle}")
            if not current.is_file():
                raise FileNotFoundError(
                    f"FlyRuler artifact manifest not found: {current}"
                )

            raw = json.loads(current.read_text(encoding="utf-8"))
            if not isinstance(raw, dict) or raw.get("schema_version") != SCHEMA_VERSION:
                raise ValueError(f"Unsupported FlyRuler artifact schema: {current}")
            kind = raw.get("kind")
            key = raw.get("key")
            metadata = raw.get("metadata")
            dependency_entries = raw.get("dependencies")
            file_entries = raw.get("files")
            if (
                not isinstance(kind, str)
                or kind not in {"system", "plan", "backend", "native", "project"}
                or not isinstance(key, str)
                or not isinstance(metadata, dict)
                or not isinstance(dependency_entries, dict)
                or not isinstance(file_entries, dict)
            ):
                raise ValueError(f"Malformed FlyRuler artifact manifest: {current}")

            active.append(current)
            dependencies: dict[str, Artifact] = {}
            for name, relative in dependency_entries.items():
                if not isinstance(name, str) or not isinstance(relative, str):
                    raise ValueError(f"Invalid artifact dependency in {current}")
                dependencies[name] = load_manifest(
                    (current.parent / relative).resolve()
                )
            active.pop()

            # Dependency files are exposed through the child artifact. Shared
            # graph nodes may be reached through more than one edge; identical
            # role/path pairs are harmless, while two distinct files claiming
            # the same typed role make public lookup ambiguous and are rejected.
            files: dict[ArtifactFile, Path] = {}
            for dependency in dependencies.values():
                for role, dependency_file in dependency.files.items():
                    existing = files.get(role)
                    if existing is not None and existing != dependency_file:
                        raise ValueError(
                            f"Duplicate artifact file role {role.value!r}: "
                            f"{existing} and {dependency_file}"
                        )
                    files[role] = dependency_file

            for raw_role, raw_entry in file_entries.items():
                if not isinstance(raw_role, str) or not isinstance(raw_entry, dict):
                    raise ValueError(f"Invalid artifact file entry in {current}")
                try:
                    role = ArtifactFile(raw_role)
                except ValueError as error:
                    raise ValueError(
                        f"Unknown artifact file role {raw_role!r}: {current}"
                    ) from error
                relative = raw_entry.get("path")
                size = raw_entry.get("size")
                checksum = raw_entry.get("checksum")
                if (
                    not isinstance(relative, str)
                    or not isinstance(size, int)
                    or not isinstance(checksum, str)
                ):
                    raise ValueError(
                        f"Incomplete artifact file entry {raw_role!r}: {current}"
                    )
                target = (current.parent / relative).resolve()
                if not target.is_file():
                    raise ValueError(f"Artifact file is missing: {target}")
                data = target.read_bytes()
                if len(data) != size or hashlib.sha256(data).hexdigest() != checksum:
                    raise ValueError(f"Artifact checksum mismatch: {target}")
                existing = files.get(role)
                if existing is not None and existing != target:
                    raise ValueError(
                        f"Duplicate artifact file role {role.value!r}: "
                        f"{existing} and {target}"
                    )
                files[role] = target

            artifact = Artifact(
                kind=cast(ArtifactKind, kind),
                key=key,
                path=current.parent,
                cache_hit=cache_hit,
                files=files,
                dependencies=dependencies,
                metadata=cast(dict[str, object], metadata),
            )
            loaded[current] = artifact
            return artifact

        artifact = load_manifest(manifest_path)
        if expected_kind is not None and artifact.kind != expected_kind:
            raise ValueError(
                f"Expected FlyRuler {expected_kind} artifact, got "
                f"{artifact.kind}: {manifest_path}"
            )
        return artifact

    def locate_backend(
        self, source: PyIrBuilder, spec: BackendArtifactSpec
    ) -> BackendArtifactLocation:
        """Compute system/plan/backend keys without invoking the Rust compiler."""
        canonical_ir = self.system_schema(source, include_exprs=True)
        system_key = self.content_key(
            {"schema": SCHEMA_VERSION, "system_ir": canonical_ir}
        )

        extension = Path(_core.__file__)
        compiler_digest = hashlib.sha256(extension.read_bytes())
        compiler_digest.update(f"plan-schema:{PLAN_SCHEMA_VERSION}".encode())
        compiler_fingerprint = compiler_digest.hexdigest()
        plan_key = self.content_key(
            {
                "schema": PLAN_SCHEMA_VERSION,
                "system": system_key,
                "compiler": compiler_fingerprint,
            }
        )

        codegen_dir = Path(__file__).resolve().parent / "codegen"
        backend_paths = tuple(sorted(codegen_dir.rglob("*.py"))) + tuple(
            sorted(codegen_dir.rglob("*.jinja2"))
        )
        distribution = {"numpy": "numpy", "casadi": "casadi", "jax": "jax"}.get(
            spec.backend
        )
        backend_key = self.content_key(
            {
                "schema": SCHEMA_VERSION,
                "plan": plan_key,
                "backend": spec.backend,
                "backend_library": (
                    importlib.metadata.version(distribution)
                    if distribution is not None
                    else "custom"
                ),
                "dt": spec.dt,
                "integrator": spec.integrator,
                "so3_integrator": spec.so3_integrator,
            },
            backend_paths,
        )
        model_name = re.sub(r"[^a-zA-Z0-9_.-]+", "_", source.name).strip("_") or "model"
        system_dir = self.root / model_name / system_key
        return BackendArtifactLocation(
            root=self.root,
            system_key=system_key,
            plan_key=plan_key,
            backend_key=backend_key,
            system_dir=system_dir,
            plan_dir=system_dir / "plans" / plan_key,
            backend_dir=system_dir / "backends" / spec.backend / backend_key,
        )

    def load_plan(self, location: BackendArtifactLocation) -> PyCompiledPlan | None:
        manifest = location.plan_dir / "manifest.json"
        if not manifest.is_file():
            return None
        artifact = self.open(manifest, expected_kind="plan")
        if artifact.metadata.get("plan_schema_version") != PLAN_SCHEMA_VERSION:
            raise ValueError(f"Unsupported FlyRuler plan artifact: {manifest}")
        return PyCompiledPlan.from_artifact_bytes(
            artifact.file(ArtifactFile.COMPILED_PLAN).read_bytes()
        )

    def publish_backend(
        self,
        *,
        source: PyIrBuilder,
        plan: PyCompiledPlan,
        plan_bytes: bytes,
        module: GeneratedModule[ArrayT],
        location: BackendArtifactLocation,
        spec: BackendArtifactSpec,
    ) -> Artifact:
        """Publish system, plan, and backend in dependency order.

        Payload collection happens only when the system manifest is absent.
        This is the key warm-cache invariant for large models: a new backend or
        integration setting reuses the already compressed system assets.
        """
        system_path = location.system_dir / "system"
        system_manifest = system_path / "manifest.json"
        if system_manifest.is_file():
            system_artifact = self.open(system_manifest, expected_kind="system")
        else:
            system_ir = system_path / "system_ir.json"
            self.write_json(
                system_ir,
                self.system_schema(source, include_exprs=False),
            )
            arrays = PAYLOADS.collect(plan.param_defaults)
            arrays.update(PAYLOADS.collect(plan.resources))
            system_files = {ArtifactFile.SYSTEM_IR: system_ir}
            if arrays:
                assets = system_path / "assets.npz"
                staging = assets.with_name(f".{assets.name}.{os.getpid()}.tmp.npz")
                PAYLOADS.save(staging, arrays)
                staging.replace(assets)
                system_files[ArtifactFile.ASSETS] = assets
            system_artifact = self.publish(
                system_path,
                kind="system",
                key=location.system_key,
                metadata={"name": source.name},
                dependencies={},
                files=system_files,
            )

        plan_file = location.plan_dir / "compiled_plan.bin.zst"
        self.write_bytes(plan_file, plan_bytes)
        layout = plan.layout
        plan_summary = location.plan_dir / "plan_summary.json"
        self.write_json(
            plan_summary,
            {
                "schema_version": PLAN_SCHEMA_VERSION,
                "execution_order": plan.execution_order,
                "blocks": sorted(plan.block_programs),
                "resources": sorted(plan.resources),
                "parameter_defaults": sorted(plan.param_defaults),
                "dimensions": None
                if layout is None
                else {
                    "x": layout.dimensions.n_continuous_states,
                    "xd": layout.dimensions.n_discrete_states,
                    "u": layout.dimensions.n_inputs,
                    "p": layout.dimensions.n_parameters,
                    "y": layout.dimensions.n_outputs,
                    "e": plan.effect_plan.total_size,
                },
            },
        )
        plan_artifact = self.publish(
            location.plan_dir,
            kind="plan",
            key=location.plan_key,
            metadata={"plan_schema_version": PLAN_SCHEMA_VERSION},
            dependencies={"system": system_artifact},
            files={
                ArtifactFile.COMPILED_PLAN: plan_file,
                ArtifactFile.PLAN_SUMMARY: plan_summary,
            },
        )

        source_path = location.backend_dir / f"generated_{spec.backend}_flyruler.py"
        self.write_bytes(source_path, module.source_code.encode())
        backend_files = {
            ArtifactFile.BACKEND_SOURCE: source_path,
            ArtifactFile.LAYOUT: location.backend_dir
            / f"generated_{spec.backend}_layout.md",
        }
        if spec.backend == "casadi":
            backend_files.update(
                {
                    ArtifactFile.CONTINUOUS_FUNCTION: location.backend_dir
                    / "continuous.casadi",
                    ArtifactFile.CONSTRAIN_FUNCTION: location.backend_dir
                    / "constrain.casadi",
                    ArtifactFile.DISCRETE_FUNCTION: location.backend_dir
                    / "discrete.casadi",
                }
            )
        distribution = {"numpy": "numpy", "casadi": "casadi", "jax": "jax"}.get(
            spec.backend
        )
        return self.publish(
            location.backend_dir,
            kind="backend",
            key=location.backend_key,
            metadata={
                "backend": spec.backend,
                "backend_library": (
                    importlib.metadata.version(distribution)
                    if distribution is not None
                    else "custom"
                ),
                "dt": spec.dt,
                "integrator": spec.integrator,
                "so3_integrator": spec.so3_integrator,
            },
            dependencies={"plan": plan_artifact},
            files=backend_files,
        )
