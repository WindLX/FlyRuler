"""将模型程序或已生成目标导出为独立源码工程。"""

from __future__ import annotations

import importlib.metadata
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from fly_ruler_core.artifacts._contracts import _validate_project
from fly_ruler_core.artifacts.project import (
    _SOURCE_PROJECT_VERSION,
    SourceProject,
    _project_metadata,
    _ProjectDraft,
)
from fly_ruler_core.artifacts.store import _ArtifactStore
from fly_ruler_core.artifacts.target import TargetKind, TargetProgram
from fly_ruler_core.artifacts.types import ArtifactFile
from fly_ruler_core.codegen.options import CasadiOptions, CompileOptions
from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.operators._requirements import (
    _operator_inputs,
    _validate_requirements,
)

from ._filesystem import _normalized_path
from .operation import OperationContext, _CompilationReporter

if TYPE_CHECKING:
    from fly_ruler_core.artifacts import Artifact
    from fly_ruler_core.codegen.python.analysis import _PythonPlanAnalysis

    from .targets import CppTarget, Px4Target


__all__ = ["export"]


def export(
    source: ModelProgram | TargetProgram[object],
    *,
    target: CppTarget | Px4Target,
    output_dir: str | Path,
    context: OperationContext | None = None,
    overwrite: bool = False,
) -> SourceProject:
    """导出现有C++或PX4工程，并写入统一的完整部署描述。

    Args:
        source: 后端无关程序或已经生成的目标程序。
        target: CppTarget或Px4Target工程设置。
        output_dir: 用户拥有的交付目录。
        context: 显式存储、缓存和报告设置。
        overwrite: 是否替换非空输出目录。

    Returns:
        可独立构建的SourceProject，含本地模型闭包和完整文件清单。

    Raises:
        TypeError: 源程序或工程目标类型不受支持。
        FileExistsError: 输出目录非空且不允许覆盖。
        FileNotFoundError: 只读缓存缺少必要阶段。
        RuntimeError: 工程lowering或生成失败。
        ValueError: 工程契约与模型不一致，或重新生成表达式所需的算子实现不匹配。
    """
    import fly_ruler_core.targets as targets
    from fly_ruler_core.artifacts.casadi import _read_graph
    from fly_ruler_core.codegen.casadi.project import _emit_project
    from fly_ruler_core.codegen.python.analysis import _analyze_plan

    context = context or OperationContext()
    program = source.program if isinstance(source, TargetProgram) else source
    if not isinstance(program, ModelProgram):
        raise TypeError("export requires ModelProgram or TargetProgram")
    if not isinstance(target, targets.CppTarget | targets.Px4Target):
        raise TypeError("export requires CppTarget or Px4Target")
    options = (
        CompileOptions(
            source.description.prune_unused,
            CasadiOptions(overrides=source.description.block_modes),
        )
        if isinstance(source, TargetProgram)
        else CompileOptions()
    )
    reusable = (
        isinstance(source, TargetProgram)
        and source.description.backend == "casadi"
        and source.description.kind is TargetKind.PYTHON
    )
    if reusable:
        assert isinstance(source, TargetProgram)
        requirements = source.description.operator_requirements
        operator_fingerprint: list[dict[str, object]] = []
        source_graph_key = source.artifact.key
    else:
        requirements, operator_fingerprint = _operator_inputs(
            program.plan._operator_calls_json(prune_unused=options.prune_unused),
            "casadi",
        )
        source_graph_key = None

    def emit(
        stage: Path, identity: str, reporter: _CompilationReporter
    ) -> _ProjectDraft:
        """为本次导出准备或复用符号图，交付工程文件草稿而不执行工程构建。"""
        analysis: _PythonPlanAnalysis | None
        if reusable:
            assert isinstance(source, TargetProgram)
            graph = _read_graph(source.artifact.files)
            decisions = source.description.block_decisions
            analysis = _analyze_plan(
                program.plan,
                "casadi",
                prune_unused=options.prune_unused,
                operator_requirements=requirements,
                resource_map=program.resources,
                assets=program.assets,
            )
            if analysis.resources.specs or any(
                ref["size"] for ref in analysis.assets.literals.values()
            ):
                _validate_requirements(requirements, codegen=True)
        else:
            from fly_ruler_core.codegen.python.generator import _PythonModuleGenerator

            analysis = _analyze_plan(
                program.plan,
                "casadi",
                prune_unused=options.prune_unused,
                resource_map=program.resources,
                operator_requirements=requirements,
                assets=program.assets,
            )
            generator: _PythonModuleGenerator = _PythonModuleGenerator(
                "casadi",
                casadi=options.casadi,
                block_paths=tuple(program.plan.block_programs),
            )
            graph = generator.build_graph(
                program.plan,
                program.layout,
                dt=program.settings.dt,
                integrator=program.settings.integrator,
                so3_integrator=program.settings.so3_integrator,
                prune_unused=options.prune_unused,
                analysis=analysis,
                resource_map=program.resources,
                assets=program.assets,
            )
            decisions = (
                ()
                if analysis.casadi is None
                else analysis.casadi.finish(
                    [q.block_path for q in analysis.jacobian_plans]
                )
            )
            _validate_requirements(requirements, codegen=True)
        return _emit_project(
            program,
            graph,
            target,
            stage,
            identity,
            options=options,
            analysis=analysis,
            casadi_block_plan=decisions,
            reporter=reporter,
            source_target_key=source_graph_key,
        )

    return _publish_project(
        program,
        target,
        options,
        emit,
        output_dir,
        overwrite,
        context,
        operator_fingerprint=operator_fingerprint,
        source_graph_key=source_graph_key,
    )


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


def _publish_project(
    program: ModelProgram,
    target: CppTarget | Px4Target,
    options: CompileOptions,
    emit: Callable[[Path, str, _CompilationReporter], _ProjectDraft],
    output_dir: str | Path,
    overwrite: bool,
    context: OperationContext,
    *,
    operator_fingerprint: list[dict[str, object]],
    source_graph_key: str | None,
) -> SourceProject:
    """通过共同事务发布并交付完整源码工程。"""
    from fly_ruler_core.artifacts._publication import (
        _copy_closed,
        _model_metadata,
        _staged_output,
        _write_inventory,
        _write_model,
    )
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
    project_inputs = {
        "target": kind,
        "casadi_options": options.casadi._metadata(),
        "source_project_version": _SOURCE_PROJECT_VERSION,
    }
    templates = Path(__file__).resolve().parent / "codegen" / "casadi"
    fingerprints = tuple(
        sorted(
            path
            for directory in (
                templates,
                templates.parent.parent / "operators",
                templates.parent.parent / "_numeric",
            )
            for path in directory.rglob("*")
            if path.is_file()
            and path.suffix
            in (".py", ".jinja2", ".h", ".hpp", ".cpp", ".c", ".cmake", ".txt")
        )
    ) + tuple(
        templates.parent.parent / path
        for path in (
            "artifacts/description.py",
            "artifacts/generation.py",
            "artifacts/optimization.py",
            "artifacts/project.py",
            "artifacts/target.py",
            "model/initialization.py",
        )
    )
    key = store.content_key(
        {
            **_model_metadata(program),
            **project_inputs,
            "project_request": asdict(target),
            "prune_unused": options.prune_unused,
            "source_graph": source_graph_key,
            "operators": operator_fingerprint,
            "casadi_version": importlib.metadata.version("casadi"),
        },
        fingerprints,
    )
    cache_path = store.locate(program.name, "source-project", key)
    reporter = _CompilationReporter(
        "codegen", program.name, kind, context.verbosity, context.color
    )
    artifact = _cache_entry(store, cache_path, "source-project", context, reporter)
    description = None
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
                    description = draft.description
                    _validate_project(program, description, key)
                    target_fields = {
                        **project_inputs,
                        **_project_metadata(
                            description, program_key=program.program_key
                        ),
                    }
                    files = _write_model(
                        program,
                        stage,
                        generated=description,
                        target_fields=target_fields,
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
                        metadata={**_model_metadata(program), **target_fields},
                        dependencies={},
                        files=files,
                    )
                artifact = store.open(
                    cache_path, expected_kind="source-project", cache_hit=False
                )
    if artifact.cache_hit:
        reporter.event("project", "cache_hit", message=str(cache_path))
    if description is None:
        from fly_ruler_core.artifacts.codec import _read_project

        restored = _read_project(artifact)
        description = restored.description
        program = restored.program
    _copy_closed(artifact, destination, overwrite=overwrite)
    delivered = store.open(
        destination, expected_kind="source-project", cache_hit=artifact.cache_hit
    )
    return SourceProject(program, description, delivered, reporter.finish())
