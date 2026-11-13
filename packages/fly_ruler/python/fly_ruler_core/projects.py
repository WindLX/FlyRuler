"""将模型程序或已生成目标导出为独立源码工程。"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from fly_ruler_core.artifacts.target import TargetKind, TargetProgram
from fly_ruler_core.codegen.options import CasadiOptions, CompileOptions
from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.operators._requirements import (
    _requirements,
    _restore_requirements,
    _validate_requirements,
)

from .operation import OperationContext

if TYPE_CHECKING:
    from fly_ruler_core.codegen.python.analysis import _PythonPlanAnalysis

    from .artifacts import Artifact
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
    from fly_ruler_core.artifacts.publication import _publish_project
    from fly_ruler_core.artifacts.types import ArtifactDraft
    from fly_ruler_core.codegen.casadi.blocks import _restore_block_decisions
    from fly_ruler_core.codegen.casadi.project import _emit_project
    from fly_ruler_core.codegen.python.analysis import _analyze_plan

    from .operation import _CompilationReporter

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
                program.description,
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
