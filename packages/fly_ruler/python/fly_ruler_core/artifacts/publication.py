"""管理产物暂存、完整闭包复制与原子发布。"""

from __future__ import annotations

import hashlib
import importlib.metadata
import platform
import shutil
import sysconfig
from collections.abc import Callable, Generator, Mapping
from contextlib import contextmanager
from dataclasses import asdict, replace
from pathlib import Path
from subprocess import SubprocessError
from tempfile import TemporaryDirectory, mkdtemp
from typing import TYPE_CHECKING

from fly_ruler_core._filesystem import _copy_file, _filesystem_path, _normalized_path
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.model.program import ModelProgram, TargetProgram
from fly_ruler_core.operation import (
    CompilationReport,
    OperationContext,
    _CompilationReporter,
)
from fly_ruler_core.operators._requirements import (
    _CallRequirement,
    _fingerprint,
    _requirements,
)

from ._assets import _write_assets
from .description import _describe_program, _effects_layout
from .store import _ArtifactStore
from .types import Artifact, ArtifactDraft, ArtifactFile

if TYPE_CHECKING:
    from fly_ruler_core.targets import CppTarget, Px4Target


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
        for role, original in artifact.files.items():
            path = stage / "files" / role.value / original.name
            path.parent.mkdir(parents=True, exist_ok=True)
            _copy_file(original, path, stage="save_artifact_closure")
            files[role] = path
        store.publish(
            stage,
            kind=artifact.kind,
            key=artifact.key,
            metadata=artifact.metadata,
            dependencies={},
            files=files,
        )
    return destination


def _save(
    value: ModelProgram | TargetProgram[object],
    *,
    output_dir: str | Path,
    overwrite: bool = False,
) -> Path:
    """保存模型事实或复制已发布目标的完整闭包，不读取当前注册表重新解释实现。"""
    if isinstance(value, TargetProgram):
        return _copy_closed(value.artifact, output_dir, overwrite=overwrite)
    if not isinstance(value, ModelProgram):
        raise TypeError(
            "save requires ModelProgram or TargetProgram, not a runtime instance"
        )
    destination = _normalized_path(output_dir)
    with _staged_output(destination, overwrite=overwrite) as stage:
        store = _ArtifactStore(stage)
        files = _write_model(value, stage)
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
        "name": program.name,
        "plan_key": program.plan_key,
        "program_key": program.program_key,
        "model_program_version": 2,
        "effects_layout": _effects_layout(program),
        "dt": program.settings.dt,
        "integrator": program.settings.integrator,
        "so3_integrator": program.settings.so3_integrator,
    }


def _write_model(
    program: ModelProgram,
    stage: Path,
    *,
    options: CompileOptions | None = None,
    target: Mapping[str, object] | None = None,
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
    store.write_json(
        files[ArtifactFile.MODEL_INFO],
        _describe_program(program, options=options, target=target),
    )
    store.write_json(
        files[ArtifactFile.LAYOUT],
        {
            kind: {
                "kind": space.kind,
                "total_size": space.total_size,
                "variables": [
                    {
                        **{
                            key: value
                            for key, value in asdict(info).items()
                            if key != "dim"
                        },
                        "shape": info.dim,
                    }
                    for info in space.infos
                ],
            }
            for kind, space in program.description.spaces.items()
        },
    )
    if program.assets:
        arrays = directory / "assets.npz"
        _write_assets(arrays, program.assets)
        files[ArtifactFile.ASSETS] = arrays
    return files


def _target_inputs(
    program: ModelProgram, target: object, options: CompileOptions
) -> tuple[dict[str, object], tuple[_CallRequirement, ...], tuple[Path, ...]]:
    """解析本次生成身份，不装载数值执行适配器。"""

    from fly_ruler_core import targets
    from fly_ruler_core.codegen.casadi.builder import _native_toolchain_info

    metadata: dict[str, object]
    if isinstance(target, targets.NativeTarget | targets.NativeBatchTarget):
        batch = (
            target.batch_size if isinstance(target, targets.NativeBatchTarget) else None
        )
        metadata = {
            "backend": "numpy",
            "backend_options": {},
            "target": "native_batch" if batch is not None else "native",
            "target_config": {
                "batch_size": batch,
                "num_threads": target.num_threads
                if isinstance(target, targets.NativeBatchTarget)
                else None,
                "build_type": target.build_type,
                "resource_mode": target.resource_mode,
                "denormal_mode": target.denormal_mode,
            },
            "batch_size": batch,
            "denormal_mode": target.denormal_mode,
            "toolchain": _native_toolchain_info(target.build),
            "platform": platform.system(),
            "machine": platform.machine(),
            "python_abi": sysconfig.get_config_var("SOABI"),
            "pybind11_version": importlib.metadata.version("pybind11"),
        }
        generation_backend = "casadi"
    elif isinstance(target, targets.PythonTarget):
        metadata = {
            "backend": target.backend.name,
            "backend_options": dict(target.backend.options),
            "target": "python",
        }
        generation_backend = target.backend.name
    elif target in (targets.numpy, targets.jax, targets.casadi):
        metadata = {"backend": target.name, "backend_options": {}, "target": "python"}
        generation_backend = target.name
    else:
        raise TypeError(f"Unsupported compiler target: {target!r}")
    if generation_backend == "casadi":
        metadata["casadi_version"] = importlib.metadata.version("casadi")
    requirements = _requirements(
        program.plan._operator_calls_json(prune_unused=options.prune_unused),
        generation_backend,
    )
    codegen = Path(__file__).resolve().parent.parent / "codegen"
    # Include the numerical method definitions as well as generated ABI code.
    fingerprints = tuple(
        sorted(
            path
            for directory in (
                codegen,
                codegen.parent / "integrator",
                codegen.parent / "operators",
            )
            for path in directory.rglob("*")
            if path.is_file()
            and path.suffix in (".py", ".jinja2", ".cpp", ".h", ".hpp", ".cmake")
        )
    ) + (
        Path(__file__).with_name("description.py"),
        Path(__file__).with_name("casadi.py"),
        codegen.parent / "model" / "operators.py",
        codegen.parent / "model" / "description.py",
        codegen.parent / "model" / "assets.py",
        codegen.parent / "compiler" / "generation.py",
    )
    return metadata, requirements, fingerprints


def _publish_target(
    program: ModelProgram,
    target: object,
    options: CompileOptions,
    emit: Callable[[Path, str, _CompilationReporter], ArtifactDraft],
    context: OperationContext,
) -> tuple[Artifact, CompilationReport | None]:
    """发布一个闭合目标，仅在缓存未命中时调用发射函数。"""

    from fly_ruler_core.operation import _CompilationReporter

    owner: TemporaryDirectory[str] | None = None
    if context.store is None:
        owner = TemporaryDirectory(prefix="flyruler-target-")
        root = Path(owner.name)
    else:
        root = context.store
    store = _ArtifactStore(root)
    metadata, requirements, fingerprints = _target_inputs(program, target, options)
    key = store.content_key(
        {
            **_model_metadata(program),
            **metadata,
            "prune_unused": options.prune_unused,
            "casadi_options": options.casadi._metadata(),
            "operators": _fingerprint(requirements),
        },
        fingerprints,
    )
    destination = store.locate(program.name, "target-program", key)
    reporter = _CompilationReporter(
        "compile",
        program.name,
        str(
            metadata["backend"]
            if metadata["target"] == "python"
            else metadata["target"]
        ),
        context.verbosity,
        context.color,
    )

    def cached_report(artifact: Artifact) -> CompilationReport:
        """从缓存元数据恢复 Block 决策诊断，不重新分析、生成或绑定数值函数。"""
        from fly_ruler_core.codegen.casadi.blocks import _restore_block_decisions

        for decision in _restore_block_decisions(
            artifact.metadata.get("casadi_blocks", [])
        ):
            reporter.event(
                "casadi_block",
                "completed",
                message=decision.path,
                details=decision.details(),
            )
        reporter.event(
            "program", "cache_hit", message=str(destination), level="summary"
        )
        return reporter.finish(details={"cache": "hit"})

    cached = _cache_entry(store, destination, "target-program", context, reporter)
    if cached is not None:
        return cached, cached_report(cached)
    if context.cache == "readonly":
        raise FileNotFoundError(f"FlyRuler readonly target cache miss: {destination}")
    with store.lock(destination.parent / f".{key}.lock"):
        cached = _cache_entry(store, destination, "target-program", context, reporter)
        if cached is not None:
            return cached, cached_report(cached)
        with _staged_output(
            destination,
            overwrite=True,
            require_manifest=True,
            retain_failed=context.store is not None,
        ) as stage:
            reporter.event("program", "cache_miss", level="summary")
            reporter.event(
                "program",
                "started",
                details={
                    name: program.description.spaces[name].total_size
                    for name in ("x", "u", "effects")
                },
            )
            draft = emit(stage, key, reporter)
            reporter.event("program", "completed")
            reporter.event("artifact", "started")
            metadata.update(draft.metadata)
            metadata.update(_model_metadata(program))
            metadata.update(
                prune_unused=options.prune_unused,
                casadi_options=options.casadi._metadata(),
            )
            files = _write_model(program, stage, options=options, target=metadata)
            repeated = files.keys() & draft.files.keys()
            if repeated:
                raise ValueError(
                    f"Emitter owns reserved model roles: {sorted(repeated)}"
                )
            files.update(draft.files)
            store.publish(
                stage,
                kind="target-program",
                key=key,
                metadata=metadata,
                dependencies={},
                files=files,
            )
        artifact = store.open(
            destination, expected_kind="target-program", cache_hit=False
        )
    from .codec import _saved_report

    decisions = _saved_report(program.name, artifact.metadata)
    if decisions is not None:
        for event in decisions.events:
            reporter.event(
                event.stage, event.status, message=event.message, details=event.details
            )
    reporter.event("artifact", "completed", message=str(destination))
    if draft.report is not None:
        reporter.events.extend(e for e in draft.report.events if e.stage != "total")
    return replace(artifact, _owner=owner), reporter.finish(details={"cache": "miss"})


def _cache_entry(
    store: _ArtifactStore,
    destination: Path,
    kind: str,
    context: OperationContext,
    reporter: _CompilationReporter,
) -> Artifact | None:
    """按 reuse、refresh、readonly 策略查找并校验完整条目；只读缺失明确失败。"""
    if context.cache == "refresh" or not (destination / "manifest.json").is_file():
        return None
    try:
        return store.open(destination, expected_kind=kind)
    except (FileNotFoundError, ValueError) as error:
        if context.cache == "readonly":
            raise
        reporter.event("artifact", "cache_miss", message=str(error))
        return None


def _write_inventory(directory: Path) -> Path:
    """登记完整交付目录，包括可搬迁的模型源文件。"""
    path = directory / ".flyruler" / "project_inventory.json"
    records = [
        {
            "path": file.relative_to(directory).as_posix(),
            "size": file.stat().st_size,
            "checksum": hashlib.sha256(file.read_bytes()).hexdigest(),
        }
        for file in sorted(directory.rglob("*"))
        if file.is_file() and file != path and file != directory / "manifest.json"
    ]
    _ArtifactStore(directory).write_json(path, {"files": records})
    return path


def _deliver_project(
    artifact: Artifact, output_dir: Path, *, overwrite: bool
) -> Artifact:
    """交付已校验工程目录，保留 CMake 工程原有的文件层级。"""
    with _staged_output(
        output_dir, overwrite=overwrite, require_manifest=True
    ) as stage:
        shutil.copytree(artifact.path, stage, dirs_exist_ok=True)
        files = {
            role: stage / path.relative_to(artifact.path)
            for role, path in artifact.files.items()
        }
        readme = files.get(ArtifactFile.README)
        if readme is not None:
            readme.write_text(
                readme.read_text(encoding="utf-8").replace(
                    "@FLYRULER_OUTPUT_DIR@", str(output_dir)
                ),
                encoding="utf-8",
            )
        files[ArtifactFile.PROJECT_INVENTORY] = _write_inventory(stage)
        _ArtifactStore(stage).publish(
            stage,
            kind="source-project",
            key=artifact.key,
            metadata=artifact.metadata,
            dependencies={},
            files=files,
        )
    return _ArtifactStore(output_dir).open(
        output_dir, expected_kind="source-project", cache_hit=artifact.cache_hit
    )


def _publish_project(
    program: ModelProgram,
    target: CppTarget | Px4Target,
    options: CompileOptions,
    emit: Callable[[Path, str, _CompilationReporter], ArtifactDraft],
    output_dir: str | Path,
    overwrite: bool,
    context: OperationContext,
    *,
    requirements: tuple[_CallRequirement, ...],
    source_graph_key: str | None,
) -> tuple[Artifact, CompilationReport]:
    """通过共同事务发布并交付完整源码工程。"""

    from fly_ruler_core.operation import _CompilationReporter
    from fly_ruler_core.targets import CppTarget

    destination = _normalized_path(output_dir)
    if destination.exists():
        if not destination.is_dir():
            raise NotADirectoryError(destination)
        if any(destination.iterdir()) and not overwrite:
            raise FileExistsError(f"Output directory is not empty: {destination}")
    owner: TemporaryDirectory[str] | None = None
    if context.store is None:
        owner = TemporaryDirectory(prefix="flyruler-project-")
        root = Path(owner.name)
    else:
        root = context.store
    store = _ArtifactStore(root)
    kind = "cpp_project" if isinstance(target, CppTarget) else "px4_module"
    metadata = {
        **_model_metadata(program),
        **asdict(target),
        "target": kind,
        "kind": kind,
        "prune_unused": options.prune_unused,
        "casadi_options": options.casadi._metadata(),
    }
    templates = Path(__file__).resolve().parent.parent / "codegen" / "casadi"
    fingerprints = tuple(
        sorted(
            path
            for directory in (templates, templates.parent.parent / "operators")
            for path in directory.rglob("*")
            if path.is_file()
            and path.suffix in (".py", ".jinja2", ".h", ".hpp", ".cpp", ".cmake")
        )
    ) + (Path(__file__).with_name("description.py"),)
    key = store.content_key(
        {
            **metadata,
            "source_graph": source_graph_key,
            "operators": _fingerprint(requirements),
            "casadi_version": importlib.metadata.version("casadi"),
        },
        fingerprints,
    )
    cache_path = store.locate(program.name, "source-project", key)
    reporter = _CompilationReporter(
        "codegen", program.name, kind, context.verbosity, context.color
    )
    artifact = _cache_entry(store, cache_path, "source-project", context, reporter)
    report: CompilationReport | None = None
    if artifact is None:
        if context.cache == "readonly":
            raise FileNotFoundError(f"Readonly project cache miss: {cache_path}")
        with store.lock(cache_path.parent / f".{key}.lock"):
            artifact = _cache_entry(
                store, cache_path, "source-project", context, reporter
            )
            if artifact is None:
                with _staged_output(
                    cache_path,
                    overwrite=True,
                    require_manifest=True,
                    retain_failed=context.store is not None,
                ) as stage:
                    draft = emit(stage, key, reporter)
                    report = draft.report
                    metadata.update(draft.metadata)
                    files = _write_model(
                        program,
                        stage,
                        options=options,
                        target=metadata,
                        model_dir=stage / ".flyruler" / "model",
                        description_path=stage / "flyruler_model.json",
                    )
                    repeated = files.keys() & draft.files.keys()
                    if repeated:
                        raise ValueError(
                            f"Emitter owns reserved model roles: {sorted(repeated)}"
                        )
                    files.update(draft.files)
                    files[ArtifactFile.PROJECT_INVENTORY] = _write_inventory(stage)
                    store.publish(
                        stage,
                        kind="source-project",
                        key=key,
                        metadata=metadata,
                        dependencies={},
                        files=files,
                    )
                artifact = store.open(
                    cache_path, expected_kind="source-project", cache_hit=False
                )
    if artifact.cache_hit:
        reporter.event("project", "cache_hit", message=str(cache_path))
    delivered = _deliver_project(artifact, destination, overwrite=overwrite)
    return delivered, report or reporter.finish()
