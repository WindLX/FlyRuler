"""恢复已准备模型与已生成目标事实，不创建运行实例。"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Literal, cast

if TYPE_CHECKING:
    from fly_ruler_core.operation import CompilationReport

from pydantic import TypeAdapter

from fly_ruler_core._core import PyCompiledPlan
from fly_ruler_core.artifacts.target import (
    EntryContract,
    TargetDescription,
    TargetKind,
    TargetProgram,
)
from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.model.settings import ModelSettings

from .description import _model_layout, _validate_effects_layout
from .reader import ArtifactReader
from .target import _TARGET_PROGRAM_VERSION


def _read_program(value: str | Path | ArtifactReader) -> ModelProgram:
    """从受支持闭包解码模型计划、布局与准备资源，核对完整模型身份而不重新准备。"""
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
    if reader.metadata.get("model_program_version") != 3:
        raise ValueError(
            "ModelProgram requires format version 3; regenerate this artifact"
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

    from ._assets import _read_assets

    assets = (
        _read_assets(reader.file("assets"))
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
    program = ModelProgram(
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
    layout = json.loads(reader.file("layout").read_text())
    if layout != json.loads(json.dumps(_model_layout(program))):
        raise ValueError("Saved layout does not match the model program")
    return program


def _read_target(value: str | Path | ArtifactReader) -> TargetProgram:
    """恢复已发布目标的来源模型、有效描述与文件闭包，不执行源码或加载动态库。"""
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
    if metadata.get("target_program_version") != _TARGET_PROGRAM_VERSION:
        raise ValueError(
            "Unsupported TargetProgram format; read the model with "
            "artifacts.read_program() and regenerate with compiler.compile()"
        )
    prune = metadata.get("prune_unused")
    if not isinstance(prune, bool):
        raise ValueError("Target artifact has no pruning policy")
    program = _read_program(reader)
    _validate_effects_layout(program, metadata)
    return TargetProgram(
        program,
        artifact,
        _target_description(artifact.metadata, key=artifact.key, program=program),
        _saved_report(program.name, metadata),
    )


def _target_description(
    metadata: Mapping[str, object], *, key: str, program: ModelProgram
) -> TargetDescription:
    """解码确定目标的有效事实，不装载数值后端。"""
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
    entries = _decode_execution(program, metadata, batch_size=size)
    if entries["observe"].available != observe:
        raise ValueError(
            "Target observation capability disagrees with its execution contract"
        )
    prune = metadata.get("prune_unused")
    if not isinstance(prune, bool):
        raise ValueError("Target artifact has no effective pruning policy")
    modes: dict[str, Literal["mx", "sx"]] = {}
    blocks = metadata.get("casadi_blocks", [])
    if not isinstance(blocks, list):
        raise ValueError("Target has invalid effective Block representations")
    for block in blocks:
        if (
            not isinstance(block, dict)
            or not isinstance(block.get("path"), str)
            or block.get("mode") not in ("mx", "sx")
            or not isinstance(block.get("pruned"), bool)
        ):
            raise ValueError("Target has invalid effective Block representation")
        if not block["pruned"]:
            modes[block["path"]] = cast(Literal["mx", "sx"], block["mode"])
    return TargetDescription(
        TargetKind(kind),
        backend,
        key,
        size,
        cast(Mapping[str, str], options),
        native_options,
        abi,
        observe,
        prune,
        entries,
        modes,
    )


def _saved_report(
    name: str, metadata: Mapping[str, object]
) -> CompilationReport | None:
    """恢复保存的表示决策，不补造原生成操作的耗时。"""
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


_ENTRY_ADAPTER = TypeAdapter(dict[str, EntryContract])


def _decode_execution(
    program: ModelProgram,
    metadata: Mapping[str, object],
    *,
    batch_size: int | None,
) -> dict[str, EntryContract]:
    """解码生成器交付的入口事实，核对空间与形状，不按后端名字重建 ABI。"""
    raw = metadata.get("execution")
    if not isinstance(raw, Mapping) or raw.get("program_key") != program.program_key:
        raise ValueError("Target execution contract does not match its model identity")
    entries = _ENTRY_ADAPTER.validate_json(json.dumps(raw.get("entries")), strict=True)
    signatures = {
        "continuous": (
            ("xdot", "xdot"),
            ("xd_next", "xd"),
            ("y", "y"),
            ("effects", "effects"),
        ),
        "discrete": (
            ("x_next", "x"),
            ("xd_next", "xd"),
            ("y", "y"),
            ("effects", "effects"),
        ),
        "constrain": (("x", "x"),),
        "observe": (("y", "y"),),
        "flow": (("x", "x"),),
    }
    if entries.keys() != signatures.keys():
        raise ValueError(
            "Target execution contract requires all five entry declarations"
        )
    for name, entry in entries.items():
        arguments: tuple[tuple[str, str | None], ...] = (
            ("t0", None),
            ("x0", "x"),
            ("xd0", "xd"),
            ("u", "u"),
            ("p", "p"),
        )
        if name == "flow":
            arguments += (("duration_s", None),)
        if (
            tuple((a.name, a.space) for a in entry.arguments) != arguments
            or tuple((a.name, a.space) for a in entry.results) != signatures[name]
            or not entry.symbol
            or not entry.time_semantics
            or entry.duration_constraint
            != ("nonnegative" if name == "flow" else "none")
        ):
            raise ValueError("Target execution contract has an invalid entry signature")
        for argument in (*entry.arguments, *entry.results):
            shapes: tuple[tuple[int, ...], ...]
            shared: tuple[int, ...] | None
            unit: str | None
            if argument.space is None:
                shapes = ((),) if batch_size is None else ((batch_size, 1),)
                shared = (
                    () if batch_size is not None and argument.name == "t0" else None
                )
                unit = "s"
            else:
                size = program.description.spaces[argument.space].total_size
                shapes = (
                    ((size,), (size, 1))
                    if batch_size is None
                    else ((batch_size, size),)
                )
                shared = (
                    (size,)
                    if batch_size is not None and argument.name in ("u", "p")
                    else None
                )
                unit = None
            if (
                argument.shape not in shapes
                or argument.shared_shape != shared
                or argument.unit != unit
                or not argument.dtype
            ):
                raise ValueError(
                    "Target execution contract does not match its model layout"
                )
    return entries
