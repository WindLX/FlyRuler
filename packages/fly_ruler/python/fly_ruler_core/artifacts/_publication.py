"""管理产物暂存、完整闭包复制与原子发布。"""

from __future__ import annotations

import shutil
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from subprocess import SubprocessError
from tempfile import mkdtemp

from fly_ruler_core._filesystem import _copy_file, _filesystem_path, _normalized_path
from fly_ruler_core.model.program import ModelProgram

from ._assets import _write_assets
from .description import (
    _describe_program,
    _effects_layout,
    _model_layout,
)
from .manifest import _FileEntry, _ModelSection, _ProjectInventory
from .project import ProjectDescription, SourceProject
from .store import _ArtifactStore
from .target import TargetDescription, TargetProgram
from .types import Artifact, ArtifactFile


@contextmanager
def _staged_output(
    output_dir: Path,
    *,
    overwrite: bool,
    require_manifest: bool = False,
    retain_failed: bool = False,
) -> Generator[Path, None, None]:
    """从同级暂存目录发布完整目录树，失败时保留原目标。"""
    destination = _filesystem_path(_normalized_path(output_dir))
    if destination.exists():
        if not destination.is_dir():
            raise NotADirectoryError(destination)
        if any(destination.iterdir()) and not overwrite:
            raise FileExistsError(f"Output directory is not empty: {destination}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    stage = Path(mkdtemp(prefix=".stage-", dir=destination.parent))
    previous = stage.with_name(stage.name + ".previous")
    committed = False
    try:
        yield _normalized_path(stage)
        if require_manifest and not (stage / "manifest.json").is_file():
            raise FileNotFoundError(f"Incomplete artifact publication: {stage}")
        if destination.exists():
            destination.rename(previous)
        try:
            stage.rename(destination)
        except OSError:
            if previous.exists():
                previous.rename(destination)
            raise
        committed = True
    except (OSError, ValueError, RuntimeError, SubprocessError) as error:
        if retain_failed:
            error.add_note(
                f"FlyRuler build files/logs retained at {_normalized_path(stage)}"
            )
        raise
    finally:
        if stage.exists() and (committed or not retain_failed):
            shutil.rmtree(stage)
        if committed and previous.exists():
            shutil.rmtree(previous)


def _copy_closed(
    artifact: Artifact, output_dir: str | Path, *, overwrite: bool = False
) -> Path:
    """复制声明的完整文件闭包，不遗留指向目标目录之外的依赖。"""

    artifact = replace(
        _ArtifactStore(artifact.path.parent).open(artifact.path), _owner=artifact._owner
    )
    destination = _normalized_path(output_dir)
    if destination == artifact.path:
        return destination
    with _staged_output(destination, overwrite=overwrite) as stage:
        store = _ArtifactStore(stage)
        files: dict[ArtifactFile, Path] = {}
        if artifact.kind == "source-project":
            for relative in artifact._project_files:
                path = stage / relative
                path.parent.mkdir(parents=True, exist_ok=True)
                _copy_file(artifact.path / relative, path, stage="save_project_closure")
            for role, original in artifact.files.items():
                path = stage / original.relative_to(artifact.path)
                if role is ArtifactFile.PROJECT_INVENTORY:
                    path.parent.mkdir(parents=True, exist_ok=True)
                    _copy_file(original, path, stage="save_project_inventory")
                files[role] = path
        else:
            for role, original in artifact.files.items():
                path = stage / "files" / role.value / original.name
                path.parent.mkdir(parents=True, exist_ok=True)
                _copy_file(original, path, stage="save_artifact_closure")
                files[role] = path
        store.publish(
            stage,
            kind=artifact.kind,
            key=artifact.key,
            metadata=artifact._metadata,
            dependencies={},
            files=files,
        )
    return destination


def _save(
    value: ModelProgram | TargetProgram[object] | SourceProject,
    *,
    output_dir: str | Path,
    overwrite: bool = False,
) -> Path:
    """保存模型事实或复制已发布目标的完整闭包，不读取当前注册表重新解释实现。"""
    if isinstance(value, TargetProgram | SourceProject):
        return _copy_closed(value.artifact, output_dir, overwrite=overwrite)
    if not isinstance(value, ModelProgram):
        raise TypeError(
            "save requires ModelProgram, TargetProgram or SourceProject, "
            "not a runtime instance"
        )
    destination = _normalized_path(output_dir)
    with _staged_output(destination, overwrite=overwrite) as stage:
        store = _ArtifactStore(stage)
        files = _write_model(value, stage, generated=None, target_fields={})
        metadata = _model_metadata(value)
        store.publish(
            stage,
            kind="model-program",
            key=store.content_key(metadata),
            metadata=metadata,
            dependencies={},
            files=files,
        )
    return destination


def _model_metadata(program: ModelProgram) -> dict[str, object]:
    """投影模型身份、数值设置、格式版本与 effects 布局，不包含当前运行状态。"""
    return {
        **_ModelSection.from_program(program).model_dump(mode="json"),
        "effects_layout": _effects_layout(program),
    }


def _write_model(
    program: ModelProgram,
    stage: Path,
    *,
    generated: TargetDescription | ProjectDescription | None,
    target_fields: Mapping[str, object],
    binds_operators: bool = False,
    model_dir: Path | None = None,
    description_path: Path | None = None,
) -> dict[ArtifactFile, Path]:
    """写入模型、目标与工程共同使用的规范模型事实投影。"""

    store = _ArtifactStore(stage)
    directory = model_dir or stage / "model"
    files = {
        ArtifactFile.SYSTEM_IR: directory / "system_ir.json",
        ArtifactFile.PREPARED_RESOURCES: directory / "prepared_resources.json",
        ArtifactFile.COMPILED_PLAN: directory / "compiled_plan.bin.zst",
        ArtifactFile.MODEL_INFO: description_path or directory / "description.json",
        ArtifactFile.LAYOUT: directory / "layout.json",
    }
    store.write_json(files[ArtifactFile.SYSTEM_IR], dict(program.system_ir))
    store.write_bytes(files[ArtifactFile.COMPILED_PLAN], program.plan_bytes)
    store.write_json(
        files[ArtifactFile.PREPARED_RESOURCES], program.resources.to_dict()
    )
    store.write_bytes(
        files[ArtifactFile.MODEL_INFO],
        _describe_program(
            program, generated, target_fields, binds_operators=binds_operators
        )
        .to_json()
        .encode("utf-8"),
    )
    store.write_json(files[ArtifactFile.LAYOUT], _model_layout(program))
    if program.assets:
        arrays = directory / "assets.npz"
        _write_assets(arrays, program.assets)
        files[ArtifactFile.ASSETS] = arrays
    return files


def _write_inventory(directory: Path) -> Path:
    """登记完整交付目录，包括可搬迁的模型源文件。"""
    path = directory / ".flyruler" / "project_inventory.json"
    inventory = _ProjectInventory(
        files=tuple(
            _FileEntry.from_file(directory, file)
            for file in sorted(directory.rglob("*"))
            if file.is_file() and file != path and file != directory / "manifest.json"
        )
    )
    _ArtifactStore(directory).write_json(path, inventory.model_dump(mode="json"))
    return path
