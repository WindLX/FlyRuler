"""将模型程序或已生成目标导出为独立源码工程。"""

from __future__ import annotations

import importlib.metadata
import shutil
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING

from fly_ruler_core.artifacts.store import _ArtifactStore
from fly_ruler_core.artifacts.target import TargetKind, TargetProgram
from fly_ruler_core.artifacts.types import ArtifactDraft, ArtifactFile
from fly_ruler_core.codegen.options import CasadiOptions, CompileOptions
from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.operators._requirements import (
    _CallRequirement,
    _fingerprint,
    _requirements,
    _restore_requirements,
    _validate_requirements,
)

from ._filesystem import _normalized_path
from .operation import OperationContext, _CompilationReporter

if TYPE_CHECKING:
    from fly_ruler_core.artifacts import Artifact
    from fly_ruler_core.codegen.python.analysis import _PythonPlanAnalysis

    from .operation import CompilationReport
    from .targets import CppTarget, Px4Target


__all__ = ["SourceProject", "export"]


@dataclass(frozen=True)
class SourceProject:
    """已交付的可独立构建工程、模型闭包和部署描述。"""

    output_dir: Path
    """交付工程根目录。"""
    target: str
    """工程目标种类。"""
    artifact: Artifact
    """闭合source-project清单与文件视图。"""
    build_hint: str
    """构建工程的命令提示。"""
    compilation_report: CompilationReport
    """工程生成和缓存事件报告。"""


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
        ValueError: 复用的目标函数图与模型的effects布局身份不一致。
    """
    import fly_ruler_core.targets as targets
    from fly_ruler_core.artifacts.casadi import _read_graph
    from fly_ruler_core.artifacts.description import _validate_effects_layout
    from fly_ruler_core.codegen.casadi.blocks import _restore_block_decisions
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
        _validate_effects_layout(source.program, source.artifact.metadata)
        requirements = _restore_requirements(
            source.artifact.metadata.get("operators", ())
        )
        source_graph_key = source.artifact.key
    else:
        requirements = _requirements(
            program.plan._operator_calls_json(prune_unused=options.prune_unused),
            "casadi",
        )
        source_graph_key = None

    def emit(
        stage: Path, identity: str, reporter: _CompilationReporter
    ) -> ArtifactDraft:
        """为本次导出准备或复用符号图，交付工程文件草稿而不执行工程构建。"""
        analysis: _PythonPlanAnalysis | None
        if reusable:
            assert isinstance(source, TargetProgram)
            graph = _read_graph(source.artifact.files)
            decisions = _restore_block_decisions(
                source.artifact.metadata.get("casadi_blocks", [])
            )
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
        )

    artifact, report = _publish_project(
        program,
        target,
        options,
        emit,
        output_dir,
        overwrite,
        context,
        requirements=requirements,
        source_graph_key=source_graph_key,
    )
    hint = (
        "cmake -S . -B build && cmake --build build"
        if isinstance(target, targets.CppTarget)
        else f"make px4_sitl EXTERNAL_MODULES_LOCATION={artifact.path}"
    )
    return SourceProject(
        artifact.path, str(artifact.metadata["target"]), artifact, hint, report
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


def _deliver_project(
    artifact: Artifact, output_dir: Path, *, overwrite: bool
) -> Artifact:
    """交付已校验工程目录，保留 CMake 工程原有的文件层级。"""
    from fly_ruler_core.artifacts._publication import _staged_output, _write_inventory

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
    from fly_ruler_core.artifacts._publication import (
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
    metadata = {
        **_model_metadata(program),
        **asdict(target),
        "target": kind,
        "kind": kind,
        "prune_unused": options.prune_unused,
        "casadi_options": options.casadi._metadata(),
        "generation_facts_version": 1,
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
            and path.suffix in (".py", ".jinja2", ".h", ".hpp", ".cpp", ".cmake")
        )
    ) + tuple(
        templates.parent.parent / path
        for path in (
            "artifacts/description.py",
            "artifacts/generation.py",
            "artifacts/optimization.py",
            "model/initialization.py",
        )
    )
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
                    from fly_ruler_core.artifacts.optimization import OptimizationReport

                    metadata["optimization"] = asdict(
                        OptimizationReport._from_analysis(
                            program.analysis, enabled=options.prune_unused
                        )
                    )
                    files = _write_model(
                        program,
                        stage,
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
