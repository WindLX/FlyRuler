"""恢复已准备模型与已生成目标事实，不创建运行实例。"""

from __future__ import annotations

import json
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Literal, cast

from pydantic import BaseModel, Field, TypeAdapter

from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.operators._requirements import _SavedCall

from ._contracts import _validate_project, _validate_target
from .description import _model_layout, _validate_effects_layout
from .generation import BlockRepresentation
from .manifest import _ModelSection
from .optimization import OptimizationReport
from .project import (
    _SOURCE_PROJECT_VERSION,
    ProjectDescription,
    SourceProject,
)
from .reader import ArtifactReader, _read_json_object
from .target import (
    _EXECUTION_CONTRACT_VERSION,
    _TARGET_PROGRAM_VERSION,
    EntryContract,
    NativeAbi,
    NativeOptions,
    TargetDescription,
    TargetKind,
    TargetProgram,
)
from .types import Artifact, ArtifactFile


def _read_program(value: str | Path | ArtifactReader | Artifact) -> ModelProgram:
    """从受支持闭包解码模型计划、布局与准备资源，核对完整模型身份而不重新准备。"""
    reader = (
        value
        if isinstance(value, ArtifactReader | Artifact)
        else ArtifactReader(Path(value))
    )
    if reader.kind not in (
        "model-program",
        "target-program",
        "source-project",
    ):
        raise ValueError(f"Artifact has no prepared model program: {reader.kind}")
    path = reader.manifest_path if isinstance(reader, Artifact) else reader.path
    section = _ModelSection.decode(
        reader._metadata
        if isinstance(reader, Artifact)
        else reader._index.root.metadata,
        path,
    )
    settings = section.restore_settings(path)

    from fly_ruler_core.model.resources import PreparedResources

    resources = PreparedResources(
        cast(
            dict[str, dict[str, object]],
            json.loads(reader.file(ArtifactFile.PREPARED_RESOURCES).read_text()),
        )
    )
    plan_bytes = reader.file(ArtifactFile.COMPILED_PLAN).read_bytes()
    from fly_ruler_core.model.assets import SourceAssets

    from ._assets import _read_assets

    has_assets = (
        ArtifactFile.ASSETS in reader.files
        if isinstance(reader, Artifact)
        else reader.has_file(ArtifactFile.ASSETS)
    )
    assets = (
        _read_assets(reader.file(ArtifactFile.ASSETS))
        if has_assets
        else SourceAssets({})
    )
    program = ModelProgram(
        plan_bytes=plan_bytes,
        plan_key=section.plan_key,
        settings=settings,
        system_ir=_read_json_object(reader.file(ArtifactFile.SYSTEM_IR), "system_ir"),
        assets=assets,
        resources=resources,
    )
    if program.name != section.name:
        raise ValueError("ModelProgram name does not match its source topology")
    if section.program_key != program.program_key:
        raise ValueError(
            "ModelProgram identity does not match its settings, layout or resources"
        )
    layout = json.loads(reader.file(ArtifactFile.LAYOUT).read_text())
    if layout != json.loads(json.dumps(_model_layout(program))):
        raise ValueError("Saved layout does not match the model program")
    return program


def _read_target(value: str | Path | ArtifactReader) -> TargetProgram:
    """恢复已发布目标的来源模型、有效描述与文件闭包，不执行源码或加载动态库。"""
    reader = value if isinstance(value, ArtifactReader) else ArtifactReader(Path(value))
    if reader.kind != "target-program":
        raise ValueError(f"read_target requires target-program, got {reader.kind}")
    artifact = reader._index.verify()
    program = _read_program(artifact)
    return TargetProgram(
        program,
        artifact,
        _target_description(artifact, program),
    )


def _read_project(value: str | Path | Artifact) -> SourceProject:
    """恢复已校验源码工程闭包；导出路径可复用其刚发布的 Artifact。"""
    from .store import _ArtifactStore

    artifact = (
        value
        if isinstance(value, Artifact)
        else _ArtifactStore(Path(value).parent).open(
            value, expected_kind="source-project"
        )
    )
    if artifact.kind != "source-project":
        raise ValueError(f"read_project requires source-project, got {artifact.kind}")
    if artifact._metadata.get("source_project_version") != _SOURCE_PROJECT_VERSION:
        raise ValueError("Unsupported SourceProject format; regenerate this project")
    if artifact.dependencies:
        raise ValueError("SourceProject must own its model and source files locally")
    program = _read_program(artifact)
    _validate_effects_layout(program, artifact._metadata)
    description = _project_description(program, artifact._metadata)
    _validate_project(program, description, artifact.key)
    return SourceProject(program, description, artifact)


def _project_description(
    program: ModelProgram, metadata: Mapping[str, object]
) -> ProjectDescription:
    """恢复工程有效事实，复用目标执行契约与优化结果的校验。"""
    raw = metadata.get("project")
    if not isinstance(raw, dict):
        raise ValueError("SourceProject has no build description")
    entries = _saved_entries(program, metadata)
    description = _PROJECT_ADAPTER.validate_json(
        json.dumps(
            {
                **raw,
                "kind": metadata.get("target"),
                "entries": entries,
                "optimization": metadata.get("optimization"),
                "block_decisions": metadata.get("block_decisions"),
            }
        ),
        strict=True,
        extra="forbid",
    )
    return description


class _TargetFields(BaseModel):
    """目标独有的保存字段；模型段与历史生成请求不在此解释。"""

    backend: str
    backend_options: dict[str, str]
    operators: tuple[_SavedCall, ...]
    optimization: OptimizationReport
    block_decisions: tuple[BlockRepresentation, ...]


class _PythonFields(_TargetFields):
    """Python 目标保留调用者定义的后端身份，没有宿主 ABI。"""

    target: Literal["python"]


class _NativeFields(_TargetFields):
    """native 扩展的磁盘投影包含宿主三元组和显式批量大小。"""

    target: Literal["native", "native_batch"]
    batch_size: int | None
    target_config: NativeOptions
    platform: str
    machine: str
    python_abi: str
    denormal_mode: str


def _target_description(artifact: Artifact, program: ModelProgram) -> TargetDescription:
    """解码确定目标的有效事实，不装载数值后端。"""
    key, metadata = artifact.key, artifact._metadata
    if metadata.get("target_program_version") != _TARGET_PROGRAM_VERSION:
        raise ValueError(
            "Unsupported TargetProgram format; read the model with "
            "artifacts.read_program() and regenerate with compiler.compile()"
        )
    _validate_effects_layout(program, metadata)
    # 两种目标共享外层清单；只投影契约字段，拒绝在 Python 目标混入 native 字段。
    fields = _TARGET_FIELDS.validate_json(
        json.dumps(
            {
                name: metadata[name]
                for name in _NativeFields.model_fields
                if name in metadata
            }
        ),
        strict=True,
        extra="forbid",
    )
    native = None
    abi = None
    batch_size = None
    if isinstance(fields, _NativeFields):
        native = fields.target_config
        abi = NativeAbi(fields.platform, fields.machine, fields.python_abi)
        batch_size = fields.batch_size
        if fields.denormal_mode != native.denormal_mode:
            raise ValueError("Inconsistent native denormal_mode")
    entries = _ENTRY_ADAPTER.validate_json(
        json.dumps(_saved_entries(program, metadata)), strict=True, extra="forbid"
    )
    description = TargetDescription(
        kind=TargetKind(fields.target),
        backend=fields.backend,
        key=key,
        optimization=fields.optimization,
        batch_size=batch_size,
        backend_options=fields.backend_options,
        native_options=native,
        abi=abi,
        entries=entries,
        block_decisions=fields.block_decisions,
        operator_requirements=tuple(call.restore() for call in fields.operators),
    )
    _validate_target(program, description)
    return description


_TARGET_FIELDS: TypeAdapter[_PythonFields | _NativeFields] = TypeAdapter(
    Annotated[_PythonFields | _NativeFields, Field(discriminator="target")]
)
_PROJECT_ADAPTER = TypeAdapter(ProjectDescription)
_ENTRY_ADAPTER = TypeAdapter(dict[str, EntryContract])


def _saved_entries(program: ModelProgram, metadata: Mapping[str, object]) -> object:
    """先核对执行段版本与模型身份，交由对应的类型适配器一次解码入口。"""
    raw = metadata.get("execution")
    if not isinstance(raw, Mapping) or raw.get("program_key") != program.program_key:
        raise ValueError("Target execution contract does not match its model identity")
    if (
        type(raw.get("version")) is not int
        or raw.get("version") != _EXECUTION_CONTRACT_VERSION
    ):
        raise ValueError(
            "Unsupported execution contract version; regenerate this target"
        )
    if raw.keys() != {"version", "program_key", "entries"}:
        raise ValueError("Invalid execution contract fields")
    return raw["entries"]
