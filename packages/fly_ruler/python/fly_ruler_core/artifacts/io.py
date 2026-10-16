from __future__ import annotations

import json
import platform
import sysconfig
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Literal, cast

from .._core import PyCompiledPlan
from .._paths import copy_file, filesystem_path, normalized_path
from ..artifacts import Artifact, ArtifactFile, ArtifactInfo
from ..casadi_options import _restore_options
from ..codegen.assets import AssetManifest
from ..codegen.casadi.blocks import restore_block_decisions
from ..ops import _requirements, _restore_requirements, _validate_requirements
from ..payloads import PAYLOADS
from ..runtime.batch import BatchModel
from ..runtime.model import (
    CasadiModel,
    CompiledModel,
    ModelInspection,
    NumericalSettings,
    TargetKind,
)
from .store import _ArtifactStore


@contextmanager
def staged_output(output_dir: Path, *, overwrite: bool) -> Generator[Path, None, None]:
    destination = filesystem_path(normalized_path(output_dir))
    if destination.exists():
        if not destination.is_dir():
            raise NotADirectoryError(destination)
        if any(destination.iterdir()) and not overwrite:
            raise FileExistsError(f"Output directory is not empty: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(
        prefix=f".{destination.name}.stage-", dir=destination.parent
    ) as temporary:
        temporary_root = Path(temporary)
        stage = temporary_root / "output"
        stage.mkdir()
        yield stage
        previous = temporary_root / "previous"
        if destination.exists():
            destination.rename(previous)
        try:
            stage.rename(destination)
        except OSError:
            if previous.exists():
                previous.rename(destination)
            raise


def save_model[ArrayT](
    model: CompiledModel[ArrayT] | BatchModel[ArrayT],
    output_dir: str | Path,
    *,
    overwrite: bool = False,
) -> Artifact:
    destination = normalized_path(output_dir)
    inspection = model.inspect
    settings = model.settings
    metadata: dict[str, object] = {
        "name": model.description.name,
        "backend": model.backend.name,
        "backend_options": dict(model.backend.options),
        "observe_available": model.functions.observe_fn is not None,
        "target": model.provenance.kind.value,
        "dt": settings.dt,
        "integrator": settings.integrator,
        "so3_integrator": settings.so3_integrator,
        "prune_unused": settings.prune_unused,
        "casadi_options": settings.casadi._metadata(),
        "casadi_blocks": [d.details() for d in inspection._casadi_block_plan],
    }
    if inspection._operator_requirements:
        metadata["operators"] = [
            item.metadata() for item in inspection._operator_requirements
        ]
    if isinstance(model, BatchModel):
        metadata["batch_size"] = model.batch_size
    if model.provenance.kind in (TargetKind.NATIVE, TargetKind.NATIVE_BATCH):
        if model.artifact is None:
            native_info = json.loads(
                filesystem_path(
                    inspection.runtime_files[ArtifactFile.MODEL_INFO]
                ).read_text(encoding="utf-8")
            )
            if not isinstance(native_info, dict):
                raise ValueError("Native model_info must be an object")
            denormal_mode = native_info.get("denormal_mode")
        else:
            denormal_mode = model.artifact.metadata.get("denormal_mode")
        if denormal_mode not in ("inherit", "flush_to_zero"):
            raise ValueError("Invalid native denormal_mode metadata")
        metadata["denormal_mode"] = denormal_mode
        metadata.update(
            {
                "platform": platform.system(),
                "machine": platform.machine(),
                "python_abi": sysconfig.get_config_var("SOABI"),
            }
        )
    with staged_output(destination, overwrite=overwrite) as stage:
        store = _ArtifactStore(stage)
        model_dir = stage / "model"
        runtime_dir = stage / "runtime"
        model_dir.mkdir()
        runtime_dir.mkdir()
        files = {
            ArtifactFile.SYSTEM_IR: model_dir / "system_ir.json",
            ArtifactFile.COMPILED_PLAN: model_dir / "compiled_plan.bin.zst",
            ArtifactFile.LAYOUT: model_dir / "layout.json",
        }
        store.write_json(files[ArtifactFile.SYSTEM_IR], dict(inspection.system_ir))
        store.write_bytes(
            files[ArtifactFile.COMPILED_PLAN],
            bytes(inspection.raw_plan.to_artifact_bytes()),
        )
        store.write_json(
            files[ArtifactFile.LAYOUT],
            {
                kind: {
                    "kind": space.kind,
                    "total_size": space.total_size,
                    "variables": [
                        {
                            "path": info.path,
                            "name": info.name,
                            "shape": info.dim,
                            "start": info.start,
                            "size": info.size,
                            "unit": info.unit,
                            "description": info.description,
                            "has_default": info.has_default,
                            "manifold": info.manifold,
                            "representation": info.representation,
                        }
                        for info in space.infos
                    ],
                }
                for kind, space in model.description.spaces.items()
            },
        )
        if inspection.assets:
            path = model_dir / "assets.npz"
            PAYLOADS.save(path, inspection.assets)
            files[ArtifactFile.ASSETS] = path
        if isinstance(model, CasadiModel):
            from ..codegen.casadi.persistence import persist_casadi_function_set

            files.update(persist_casadi_function_set(model.function_set, runtime_dir))
        elif model.provenance.kind in (TargetKind.NATIVE, TargetKind.NATIVE_BATCH):
            module = inspection.runtime_files[ArtifactFile.NATIVE_MODULE]
            path = runtime_dir / module.name
            copy_file(module, path, stage="save_native_module")
            files[ArtifactFile.NATIVE_MODULE] = path
            for role in (
                ArtifactFile.NATIVE_RESOURCE_DESCRIPTION,
                ArtifactFile.NATIVE_RESOURCES,
                ArtifactFile.NATIVE_RESOURCE_BUILD,
            ):
                if role in inspection.runtime_files:
                    resource = inspection.runtime_files[role]
                    copied = runtime_dir / resource.name
                    copy_file(resource, copied, stage="save_native_resource")
                    files[role] = copied
        else:
            source = inspection.sources[model.backend.name]
            path = runtime_dir / "generated.py"
            store.write_bytes(path, source.encode())
            files[ArtifactFile.BACKEND_SOURCE] = path
        key = store.content_key(metadata)
        store.publish(
            stage,
            kind="bundle",
            key=key,
            metadata=metadata,
            dependencies={},
            files=files,
        )
    return _ArtifactStore(destination).open(destination, expected_kind="bundle")


def numerical_settings(metadata: Mapping[str, object]) -> NumericalSettings:
    dt = metadata.get("dt")
    integrator = metadata.get("integrator")
    so3 = metadata.get("so3_integrator")
    if not isinstance(dt, int | float) or isinstance(dt, bool):
        raise ValueError("Artifact has no numeric dt setting")
    if not isinstance(integrator, str) or so3 not in ("rkmk", "projected"):
        raise ValueError("Artifact has invalid integration settings")
    prune_unused = metadata.get("prune_unused")
    if not isinstance(prune_unused, bool):
        raise ValueError("Artifact has no pruning policy; recompile the model")
    options = metadata.get("backend_options", {})
    if not isinstance(options, dict) or not all(
        isinstance(key, str) and isinstance(value, str)
        for key, value in options.items()
    ):
        raise ValueError("Artifact has invalid backend options")
    return NumericalSettings(
        float(dt),
        integrator,
        so3,
        prune_unused,
        cast(dict[str, str], options),
        _restore_options(metadata),
    )


def inspect_artifact(
    path: str | Path | Artifact, *, system_ir: Mapping[str, object] | None = None
) -> ArtifactInfo:
    artifact = (
        path
        if isinstance(path, Artifact)
        else _ArtifactStore(Path(path).resolve().parent).open(path)
    )
    metadata = artifact.metadata
    backend = metadata.get("backend")
    target = metadata.get("target")
    batch_size = metadata.get("batch_size")
    name = metadata.get("name")
    if not isinstance(name, str):
        if system_ir is None and ArtifactFile.SYSTEM_IR in artifact.files:
            raw_ir = json.loads(
                filesystem_path(artifact.file(ArtifactFile.SYSTEM_IR)).read_text(
                    encoding="utf-8"
                )
            )
            system_ir = raw_ir if isinstance(raw_ir, dict) else None
        if system_ir is not None:
            name = system_ir.get("name")
    return ArtifactInfo(
        artifact=artifact,
        name=name if isinstance(name, str) else "",
        backend=backend if isinstance(backend, str) else None,
        target=target
        if isinstance(target, str)
        else "python"
        if artifact.kind == "program"
        else artifact.kind,
        batch_size=batch_size
        if isinstance(batch_size, int) and not isinstance(batch_size, bool)
        else None,
        settings=numerical_settings(metadata) if "dt" in metadata else None,
    )


@dataclass(frozen=True)
class ModelArchive:
    artifact: Artifact
    name: str
    backend: str
    target: Literal["python", "python_batch", "native", "native_batch"]
    batch_size: int | None
    settings: NumericalSettings
    inspection: ModelInspection


def read_model(
    path: str | Path | Artifact,
    *,
    plan: PyCompiledPlan | None = None,
    system_ir: Mapping[str, object] | None = None,
) -> ModelArchive:
    artifact = (
        path
        if isinstance(path, Artifact)
        else _ArtifactStore(Path(path).resolve().parent).open(path)
    )
    if artifact.kind not in ("bundle", "program", "native"):
        raise ValueError(f"Artifact is not a runtime model: {artifact.kind}")
    if system_ir is None:
        raw_ir = json.loads(
            filesystem_path(artifact.file(ArtifactFile.SYSTEM_IR)).read_text(
                encoding="utf-8"
            )
        )
        if not isinstance(raw_ir, dict):
            raise ValueError("Artifact system IR must be an object")
        system_ir = cast(dict[str, object], raw_ir)
    info = inspect_artifact(artifact, system_ir=system_ir)
    if info.backend is None or info.settings is None:
        raise ValueError("Runtime artifact is missing backend or numerical settings")
    if info.target not in ("python", "python_batch", "native", "native_batch"):
        raise ValueError(f"Unknown runtime artifact target: {info.target!r}")
    if info.target in ("native", "native_batch"):
        if ArtifactFile.NATIVE_RESOURCE_DESCRIPTION in artifact.files:
            descriptor = json.loads(
                filesystem_path(
                    artifact.file(ArtifactFile.NATIVE_RESOURCE_DESCRIPTION)
                ).read_text(encoding="utf-8")
            )
            if (
                not isinstance(descriptor, dict)
                or descriptor.get("abi_version") != 1
                or descriptor.get("layout_version") != 1
            ):
                raise ValueError("Unsupported native resource ABI/layout version")
        expected = {
            "platform": platform.system(),
            "machine": platform.machine(),
            "python_abi": sysconfig.get_config_var("SOABI"),
        }
        for key, actual in expected.items():
            if artifact.metadata.get(key) != actual:
                raise ValueError(
                    f"Native artifact {key} is incompatible with this environment"
                )
    if plan is None:
        plan = PyCompiledPlan.from_artifact_bytes(
            filesystem_path(artifact.file(ArtifactFile.COMPILED_PLAN)).read_bytes()
        )
    requirements = _restore_requirements(artifact.metadata.get("operators", []))
    _validate_requirements(requirements)
    expected_backend = (
        "casadi" if info.target in ("native", "native_batch") else info.backend
    )
    current_requirements = _requirements(
        plan._operator_calls_json(prune_unused=info.settings.prune_unused),
        expected_backend,
    )
    if current_requirements != requirements:
        raise ValueError(
            "Artifact operator requirements do not match its compiled plan"
        )
    if ArtifactFile.ASSETS in artifact.files:
        native_resources = ArtifactFile.NATIVE_RESOURCE_DESCRIPTION in artifact.files
        PAYLOADS.load(
            artifact.file(ArtifactFile.ASSETS),
            keys=PAYLOADS.keys(
                (plan.param_defaults, plan.state_defaults, plan.discrete_state_defaults)
            )
            if native_resources
            else None,
        )
    source = {}
    if ArtifactFile.BACKEND_SOURCE in artifact.files and info.target in (
        "python",
        "python_batch",
    ):
        source[info.backend] = filesystem_path(
            artifact.file(ArtifactFile.BACKEND_SOURCE)
        ).read_text(encoding="utf-8")
    inspection = ModelInspection(
        raw_plan=plan,
        _operator_requirements=requirements,
        _casadi_block_plan=restore_block_decisions(
            artifact.metadata.get("casadi_blocks", [])
        ),
        system_ir=system_ir,
        sources=source,
        assets=(
            PAYLOADS.collect(
                (plan.param_defaults, plan.state_defaults, plan.discrete_state_defaults)
            )
            if ArtifactFile.NATIVE_RESOURCE_DESCRIPTION in artifact.files
            else AssetManifest.from_plan(plan).arrays()
        ),
        runtime_files=artifact.files,
    )
    if (
        ArtifactFile.NATIVE_RESOURCE_DESCRIPTION in artifact.files
        and ArtifactFile.ASSETS in artifact.files
    ):
        from ..payloads import _NativePayloads

        inspection = replace(
            inspection, assets=_NativePayloads(artifact.file(ArtifactFile.ASSETS))
        )
    return ModelArchive(
        artifact,
        info.name,
        info.backend,
        cast(Literal["python", "python_batch", "native", "native_batch"], info.target),
        info.batch_size if info.target in ("native_batch", "python_batch") else None,
        info.settings,
        inspection,
    )
