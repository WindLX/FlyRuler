"""Persistent, content-addressed FlyRuler compilation artifacts."""

from __future__ import annotations

import hashlib
import importlib.metadata
import json
import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, cast

from filelock import FileLock

from . import _core
from ._core import PyCompiledPlan, PyIrBuilder
from .artifacts import Artifact, ArtifactFile, GeneratedModule
from .basic import SO3Integrator
from .payloads import (
    collect_payload_arrays,
    transform_payloads_for_serialization,
    write_payload_npz,
)

ArtifactCachePolicy = Literal["reuse", "rebuild", "readonly", "off"]
SCHEMA_VERSION = 1
PLAN_SCHEMA_VERSION = 2


@dataclass(frozen=True)
class BackendArtifactSpec:
    backend: str
    dt: float
    integrator: str
    so3_integrator: SO3Integrator


@dataclass(frozen=True)
class BackendArtifactLocation:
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


@dataclass(frozen=True)
class ArtifactStore:
    """Own persistent artifact locations, locks, publication, and validation."""

    root: Path

    def checksum(self, path: Path) -> str:
        return _sha256(path.read_bytes())

    def lock_path(self, path: Path) -> FileLock:
        path.parent.mkdir(parents=True, exist_ok=True)
        return FileLock(str(path))

    def write_manifest(self, path: Path, value: object) -> None:
        _write_json(path, value)

    def locate_backend(
        self, source: PyIrBuilder, spec: BackendArtifactSpec
    ) -> BackendArtifactLocation:
        return locate_backend_artifact(source, self.root.resolve(), spec)

    def lock(self, location: BackendArtifactLocation) -> FileLock:
        location.plan_dir.parent.mkdir(parents=True, exist_ok=True)
        return FileLock(str(location.lock_path))

    def load_plan(self, location: BackendArtifactLocation) -> PyCompiledPlan | None:
        manifest_path = location.plan_dir / "manifest.json"
        if manifest_path.is_file():
            manifest = cast(
                dict[str, object],
                json.loads(manifest_path.read_text(encoding="utf-8")),
            )
            if (
                manifest.get("schema_version") != SCHEMA_VERSION
                or manifest.get("plan_schema_version") != PLAN_SCHEMA_VERSION
            ):
                return None
        return load_plan_artifact(location)

    def publish_backend(
        self,
        *,
        source: PyIrBuilder,
        plan: PyCompiledPlan,
        plan_bytes: bytes,
        module: GeneratedModule[object],
        location: BackendArtifactLocation,
        spec: BackendArtifactSpec,
    ) -> Artifact:
        return write_backend_artifact(
            source=source,
            plan=plan,
            plan_bytes=plan_bytes,
            module=module,
            location=location,
            spec=spec,
        )


def backend_artifact(location: BackendArtifactLocation, *, cache_hit: bool) -> Artifact:
    system_meta = location.system_dir / "system"
    files: dict[ArtifactFile, Path] = {
        ArtifactFile.SYSTEM_IR: system_meta / "system_ir.json",
        ArtifactFile.COMPILED_PLAN: location.plan_dir / "compiled_plan.bin.zst",
        ArtifactFile.PLAN_SUMMARY: location.plan_dir / "plan_summary.json",
        ArtifactFile.BACKEND_SOURCE: location.backend_dir
        / f"generated_{location.backend_dir.parent.name}_flyruler.py",
        ArtifactFile.LAYOUT: location.backend_dir
        / f"generated_{location.backend_dir.parent.name}_layout.md",
    }
    optional = {
        ArtifactFile.ASSETS: system_meta / "assets.npz",
        ArtifactFile.CONTINUOUS_FUNCTION: location.backend_dir / "continuous.casadi",
        ArtifactFile.DISCRETE_FUNCTION: location.backend_dir / "discrete.casadi",
        ArtifactFile.CONSTRAIN_FUNCTION: location.backend_dir / "constrain.casadi",
    }
    files.update({role: path for role, path in optional.items() if path.is_file()})
    return Artifact(
        kind="backend",
        key=location.backend_key,
        path=location.backend_dir,
        system_path=location.system_dir,
        manifest_path=location.manifest_path,
        cache_hit=cache_hit,
        files=files,
    )


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_json(value: object) -> bytes:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode()


def content_key(value: object, fingerprint_paths: tuple[Path, ...] = ()) -> str:
    """Return a deterministic key for an artifact configuration and templates."""
    digest = hashlib.sha256(_canonical_json(value))
    for path in sorted(fingerprint_paths):
        digest.update(path.as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _system_schema(source: PyIrBuilder, *, include_exprs: bool) -> dict[str, object]:
    schema = cast(
        dict[str, object], source._artifact_schema(include_exprs=include_exprs)
    )
    return cast(
        dict[str, object],
        transform_payloads_for_serialization(schema, mode="external"),
    )


def _compiler_fingerprint() -> str:
    extension = Path(_core.__file__)
    digest = hashlib.sha256(extension.read_bytes())
    digest.update(f"plan-schema:{PLAN_SCHEMA_VERSION}".encode())
    return digest.hexdigest()


def _backend_fingerprint() -> str:
    directory = Path(__file__).resolve().parent / "codegen"
    digest = hashlib.sha256()
    paths = sorted(directory.glob("*.py")) + sorted(
        (directory / "templates").rglob("*.jinja2")
    )
    for path in paths:
        digest.update(path.relative_to(directory).as_posix().encode())
        digest.update(path.read_bytes())
    return digest.hexdigest()


def _backend_library_version(backend: str) -> str:
    distribution = {"numpy": "numpy", "casadi": "casadi", "jax": "jax"}.get(backend)
    if distribution is None:
        return "custom"
    return importlib.metadata.version(distribution)


def locate_backend_artifact(
    source: PyIrBuilder,
    root: Path,
    spec: BackendArtifactSpec,
) -> BackendArtifactLocation:
    """Compute all artifact keys without invoking the Rust compiler."""
    canonical_ir = _system_schema(source, include_exprs=True)
    system_key = _sha256(
        _canonical_json(
            {
                "schema": SCHEMA_VERSION,
                "system_ir": canonical_ir,
            }
        )
    )
    plan_key = _sha256(
        _canonical_json(
            {
                "schema": PLAN_SCHEMA_VERSION,
                "system": system_key,
                "compiler": _compiler_fingerprint(),
            }
        )
    )
    backend_key = _sha256(
        _canonical_json(
            {
                "schema": SCHEMA_VERSION,
                "plan": plan_key,
                "backend": spec.backend,
                "backend_library": _backend_library_version(spec.backend),
                "dt": spec.dt,
                "integrator": spec.integrator,
                "so3_integrator": spec.so3_integrator,
                "codegen": _backend_fingerprint(),
            }
        )
    )
    model_name = re.sub(r"[^a-zA-Z0-9_.-]+", "_", source.name).strip("_") or "model"
    system_dir = root / model_name / system_key
    plan_dir = system_dir / "plans" / plan_key
    backend_dir = system_dir / "backends" / spec.backend / backend_key
    return BackendArtifactLocation(
        root,
        system_key,
        plan_key,
        backend_key,
        system_dir,
        plan_dir,
        backend_dir,
    )


def _write_bytes(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    staging = path.with_name(f".{path.name}.{os.getpid()}.tmp")
    staging.write_bytes(data)
    staging.replace(path)


def _write_json(path: Path, value: object) -> None:
    _write_bytes(
        path,
        json.dumps(value, indent=2, ensure_ascii=False).encode(),
    )


def read_artifact_manifest(
    path: str | Path, *, expected_kind: str
) -> tuple[Path, dict[str, object]]:
    """Read one manifest and validate every declared file."""
    resolved = Path(path).resolve()
    manifest_path = (
        resolved if resolved.name == "manifest.json" else resolved / "manifest.json"
    )
    if not manifest_path.is_file():
        raise FileNotFoundError(
            f"FlyRuler artifact manifest not found: {manifest_path}"
        )
    manifest = cast(
        dict[str, object], json.loads(manifest_path.read_text(encoding="utf-8"))
    )
    if (
        manifest.get("schema_version") != SCHEMA_VERSION
        or manifest.get("kind") != expected_kind
    ):
        raise ValueError(
            f"Unsupported FlyRuler {expected_kind} artifact: {manifest_path}"
        )
    files = manifest.get("files")
    if not isinstance(files, dict):
        raise ValueError(f"Artifact has no files table: {manifest_path}")
    for role, raw_entry in files.items():
        if not isinstance(raw_entry, dict):
            raise ValueError(f"Invalid artifact file entry {role!r}: {manifest_path}")
        entry = cast(dict[str, object], raw_entry)
        relative = entry.get("path")
        size = entry.get("size")
        checksum = entry.get("checksum")
        if (
            not isinstance(relative, str)
            or not isinstance(size, int)
            or not isinstance(checksum, str)
        ):
            raise ValueError(
                f"Incomplete artifact file entry {role!r}: {manifest_path}"
            )
        target = (manifest_path.parent / relative).resolve()
        if not target.is_file():
            raise ValueError(f"Artifact file is missing: {target}")
        data = target.read_bytes()
        if len(data) != size or _sha256(data) != checksum:
            raise ValueError(f"Artifact checksum mismatch: {target}")
    return manifest_path, manifest


def artifact_file(
    manifest_path: Path, manifest: Mapping[str, object], role: ArtifactFile
) -> Path:
    """Resolve one validated file role from a manifest."""
    files = cast(dict[str, dict[str, object]], manifest["files"])
    entry = files.get(role.value)
    if entry is None or not isinstance(entry.get("path"), str):
        raise ValueError(f"Artifact has no {role.value!r} file: {manifest_path}")
    return (manifest_path.parent / cast(str, entry["path"])).resolve()


def write_backend_artifact(
    *,
    source: PyIrBuilder,
    plan: PyCompiledPlan,
    plan_bytes: bytes,
    module: GeneratedModule[object],
    location: BackendArtifactLocation,
    spec: BackendArtifactSpec,
) -> Artifact:
    """Publish one system, plan, and backend artifact while its key lock is held."""
    system_meta = location.system_dir / "system"
    system_meta.mkdir(parents=True, exist_ok=True)
    system_json = system_meta / "system_ir.json"
    if not system_json.exists():
        _write_json(
            system_json,
            _system_schema(source, include_exprs=False),
        )
    arrays = collect_payload_arrays(plan.param_defaults)
    arrays.update(collect_payload_arrays(plan.resources))
    assets = system_meta / "assets.npz"
    if arrays and not assets.exists():
        staging_assets = assets.with_name(f".{assets.name}.{os.getpid()}.tmp.npz")
        write_payload_npz(staging_assets, arrays)
        staging_assets.replace(assets)
    system_manifest = system_meta / "manifest.json"
    if not system_manifest.exists():
        _write_json(
            system_manifest,
            {
                "schema_version": SCHEMA_VERSION,
                "kind": "system",
                "system_key": location.system_key,
                "dependencies": {},
                "files": {
                    "system_ir": {
                        "path": system_json.name,
                        "size": system_json.stat().st_size,
                        "checksum": _sha256(system_json.read_bytes()),
                    },
                    **(
                        {
                            "assets": {
                                "path": assets.name,
                                "size": assets.stat().st_size,
                                "checksum": _sha256(assets.read_bytes()),
                            }
                        }
                        if arrays
                        else {}
                    ),
                },
            },
        )

    plan_file = location.plan_dir / "compiled_plan.bin.zst"
    if not plan_file.is_file() or plan_file.read_bytes() != plan_bytes:
        _write_bytes(plan_file, plan_bytes)
    published_plan_bytes = plan_file.read_bytes()
    layout = plan.layout
    _write_json(
        location.plan_dir / "plan_summary.json",
        {
            "schema_version": PLAN_SCHEMA_VERSION,
            "system_key": location.system_key,
            "plan_key": location.plan_key,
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
            },
        },
    )
    plan_manifest = location.plan_dir / "manifest.json"
    _write_json(
        plan_manifest,
        {
            "schema_version": SCHEMA_VERSION,
            "kind": "plan",
            "plan_schema_version": PLAN_SCHEMA_VERSION,
            "system_key": location.system_key,
            "plan_key": location.plan_key,
            "compiler_fingerprint": _compiler_fingerprint(),
            "dependencies": {
                "system": os.path.relpath(system_manifest, location.plan_dir)
            },
            "files": {
                "compiled_plan": {
                    "path": plan_file.name,
                    "size": plan_file.stat().st_size,
                    "checksum": _sha256(published_plan_bytes),
                },
                "plan_summary": {
                    "path": "plan_summary.json",
                    "size": (location.plan_dir / "plan_summary.json").stat().st_size,
                    "checksum": _sha256(
                        (location.plan_dir / "plan_summary.json").read_bytes()
                    ),
                },
            },
        },
    )

    location.backend_dir.mkdir(parents=True, exist_ok=True)
    source_name = f"generated_{spec.backend}_flyruler.py"
    source_path = location.backend_dir / source_name
    _write_bytes(source_path, module.source_code.encode())
    layout_name = f"generated_{spec.backend}_layout.md"
    layout_path = location.backend_dir / layout_name
    manifest = {
        "schema_version": SCHEMA_VERSION,
        "kind": "backend",
        "system_key": location.system_key,
        "plan_key": location.plan_key,
        "backend_key": location.backend_key,
        "backend": spec.backend,
        "backend_library": _backend_library_version(spec.backend),
        "codegen_fingerprint": _backend_fingerprint(),
        "dt": spec.dt,
        "integrator": spec.integrator,
        "so3_integrator": spec.so3_integrator,
        "dependencies": {
            "system": os.path.relpath(system_manifest, location.backend_dir),
            "plan": os.path.relpath(plan_manifest, location.backend_dir),
        },
        "files": {
            "backend_source": {
                "path": source_name,
                "size": source_path.stat().st_size,
                "checksum": _sha256(module.source_code.encode()),
            },
            "layout": {
                "path": layout_name,
                "size": layout_path.stat().st_size,
                "checksum": _sha256(layout_path.read_bytes()),
            },
        },
    }
    if spec.backend == "casadi":
        function_paths = tuple(
            location.backend_dir / name
            for name in ("continuous.casadi", "constrain.casadi", "discrete.casadi")
        )
        cast(dict[str, object], manifest["files"]).update(
            {
                role.value: {
                    "path": path.name,
                    "size": path.stat().st_size,
                    "checksum": _sha256(path.read_bytes()),
                }
                for role, path in zip(
                    (
                        ArtifactFile.CONTINUOUS_FUNCTION,
                        ArtifactFile.CONSTRAIN_FUNCTION,
                        ArtifactFile.DISCRETE_FUNCTION,
                    ),
                    function_paths,
                    strict=True,
                )
            }
        )
    _write_json(location.manifest_path, manifest)
    return backend_artifact(location, cache_hit=False)


def load_plan_artifact(location: BackendArtifactLocation) -> PyCompiledPlan | None:
    """Load and validate a plan shared by backend artifacts for one system."""
    manifest_path = location.plan_dir / "manifest.json"
    if not manifest_path.is_file():
        return None
    manifest_path, manifest = read_artifact_manifest(
        manifest_path, expected_kind="plan"
    )
    if (
        manifest.get("plan_schema_version") != PLAN_SCHEMA_VERSION
        or manifest.get("system_key") != location.system_key
        or manifest.get("plan_key") != location.plan_key
        or manifest.get("compiler_fingerprint") != _compiler_fingerprint()
    ):
        raise ValueError(f"Unsupported FlyRuler plan artifact: {manifest_path}")
    plan_path = artifact_file(manifest_path, manifest, ArtifactFile.COMPILED_PLAN)
    plan_bytes = plan_path.read_bytes()
    return PyCompiledPlan.from_artifact_bytes(plan_bytes)


def read_backend_manifest(path: str | Path) -> tuple[Path, dict[str, object]]:
    return read_artifact_manifest(path, expected_kind="backend")
