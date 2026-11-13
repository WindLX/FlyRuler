"""Decode prepared model and generated target facts; never bind a runtime."""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, cast

if TYPE_CHECKING:
    from fly_ruler_core.operation import CompilationReport

from fly_ruler_core._core import PyCompiledPlan
from fly_ruler_core.compiler.options import CompileOptions, _restore_options
from fly_ruler_core.model.program import ModelProgram, TargetProgram
from fly_ruler_core.model.settings import ModelSettings
from fly_ruler_core.model.target import TargetDescription, TargetKind

from .description import _validate_effects_layout
from .reader import ArtifactReader


def read_program(value: str | Path | ArtifactReader) -> ModelProgram:
    reader = value if isinstance(value, ArtifactReader) else ArtifactReader(Path(value))
    if reader.kind not in (
        "model-program",
        "target-program",
        "source-project",
        "program",
        "native",
        "project",
    ):
        raise ValueError(f"Artifact has no prepared model program: {reader.kind}")
    if reader.metadata.get("model_program_version") != 2:
        raise ValueError(
            "ModelProgram requires format version 2; regenerate this artifact"
        )
    from fly_ruler_core.model.resources import PreparedResources

    resources = PreparedResources(
        cast(
            dict[str, dict[str, object]],
            json.loads(reader.file("prepared_resources").read_text()),
        )
    )
    program_key = reader.metadata.get("program_key")
    if not isinstance(program_key, str) or not program_key:
        raise ValueError("ModelProgram has no complete program_key")
    plan_bytes = reader.file("compiled_plan").read_bytes()
    plan = PyCompiledPlan.from_artifact_bytes(plan_bytes)
    from fly_ruler_core.model.assets import SourceAssets
    from fly_ruler_core.model.description import ModelDescription

    from ._assets import read_assets

    assets = (
        read_assets(reader.file("assets"))
        if reader.has_file("assets")
        else SourceAssets({})
    )
    metadata = reader.metadata
    dt, integrator, so3 = (
        metadata.get("dt"),
        metadata.get("integrator"),
        metadata.get("so3_integrator"),
    )
    if (
        not isinstance(dt, int | float)
        or isinstance(dt, bool)
        or not isinstance(integrator, str)
        or so3 not in ("rkmk", "projected")
    ):
        raise ValueError("Artifact has invalid model numerical settings")
    plan_key = metadata.get("plan_key")
    if not isinstance(plan_key, str) or not plan_key:
        raise ValueError("Artifact has no semantic plan_key")
    settings = ModelSettings(float(dt), integrator, so3)
    description = ModelDescription.from_plan(plan, name=cast(str, metadata["name"]))
    from fly_ruler_core.model._identity import _program_key

    if program_key != _program_key(plan_key, settings, description, resources):
        raise ValueError(
            "ModelProgram identity does not match its settings, layout or resources"
        )
    return ModelProgram(
        plan,
        settings,
        reader.topology(),
        plan_bytes,
        plan_key,
        description,
        assets,
        resources,
        program_key,
    )


def read_target(value: str | Path | ArtifactReader) -> TargetProgram:
    reader = value if isinstance(value, ArtifactReader) else ArtifactReader(Path(value))
    if reader.kind != "target-program":
        raise ValueError(f"read_target requires target-program, got {reader.kind}")
    from .store import _ArtifactStore

    artifact = _ArtifactStore(reader.path.parent).open(
        reader.path, expected_kind="target-program"
    )
    metadata = artifact.metadata
    if metadata.get("backend") == "torch" or metadata.get("target") == "python_batch":
        raise ValueError(
            "Unsupported execution target: Torch support has been withdrawn"
        )
    prune = metadata.get("prune_unused")
    if not isinstance(prune, bool):
        raise ValueError("Target artifact has no pruning policy")
    program = read_program(reader)
    _validate_effects_layout(program, metadata)
    return TargetProgram(
        program,
        artifact,
        target_description(artifact.metadata, key=artifact.key),
        CompileOptions(prune, _restore_options(metadata)),
        saved_report(program.name, metadata),
    )


def target_description(
    metadata: Mapping[str, object], *, key: str
) -> TargetDescription:
    """Decode concrete target facts without importing a numerical backend."""
    backend, kind, size = (
        metadata.get("backend"),
        metadata.get("target"),
        metadata.get("batch_size"),
    )
    if backend == "torch":
        raise ValueError(
            "Unsupported execution target: Torch support has been withdrawn"
        )
    if not isinstance(backend, str) or kind not in (
        "python",
        "native",
        "native_batch",
    ):
        raise ValueError("TargetProgram requires a supported concrete execution target")
    if size is not None and (type(size) is not int or size < 1):
        raise ValueError("TargetProgram has invalid batch size")
    options = metadata.get("backend_options", {})
    if not isinstance(options, Mapping) or not all(
        isinstance(k, str) and isinstance(v, str) for k, v in options.items()
    ):
        raise ValueError("TargetProgram has invalid backend options")
    configuration = metadata.get("target_config", {})
    if not isinstance(configuration, Mapping):
        raise ValueError("TargetProgram has invalid native configuration")
    if kind in ("native", "native_batch") and configuration.get(
        "denormal_mode"
    ) not in (
        "inherit",
        "flush_to_zero",
    ):
        raise ValueError("TargetProgram has missing or invalid denormal_mode")
    native_options: dict[str, str | int | None] = {}
    for name in (
        "resource_mode",
        "denormal_mode",
        "num_threads",
        "build_type",
        "batch_size",
    ):
        if name in configuration:
            value = configuration[name]
            if value is not None and (
                not isinstance(value, str | int) or isinstance(value, bool)
            ):
                raise ValueError(f"TargetProgram has invalid {name}")
            native_options[name] = value
    abi: dict[str, str] = {}
    for name in ("platform", "machine", "python_abi"):
        if name in metadata:
            value = metadata[name]
            if not isinstance(value, str):
                raise ValueError(f"TargetProgram has invalid {name}")
            abi[name] = value
    observe = metadata.get("observe_available")
    if not isinstance(observe, bool):
        raise ValueError("TargetProgram has invalid observation capability")
    return TargetDescription(
        TargetKind(kind),
        backend,
        key,
        size,
        cast(Mapping[str, str], options),
        native_options,
        abi,
        observe,
    )


__all__: list[str] = []


def saved_report(name: str, metadata: Mapping[str, object]) -> CompilationReport | None:
    """Recover persisted representation decisions, without inventing compile time."""
    from fly_ruler_core.operation import CompilationEvent, CompilationReport

    raw = metadata.get("casadi_blocks", [])
    if not isinstance(raw, list | tuple):
        raise ValueError("Target has invalid CasADi block decisions")
    events: list[CompilationEvent] = []
    for item in raw:
        if not isinstance(item, dict) or not all(
            isinstance(k, str) and isinstance(v, str | int | float | bool)
            for k, v in item.items()
        ):
            raise ValueError("Target has invalid CasADi block decision")
        details = cast(dict[str, str | int | float | bool], dict(item))
        events.append(
            CompilationEvent(
                "casadi_block",
                "completed",
                message=str(details.get("path", "")),
                details=details,
            )
        )
    return (
        CompilationReport("compile", name, str(metadata["backend"]), 0.0, tuple(events))
        if events
        else None
    )
