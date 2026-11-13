"""生成目标文件并组织本机构建，不绑定数值执行资源。"""

from __future__ import annotations

from pathlib import Path

from fly_ruler_core.artifacts.types import ArtifactDraft, ArtifactFile
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.operation import OperationContext, _CompilationReporter
from fly_ruler_core.operators._requirements import _validate_requirements
from fly_ruler_core.targets import NativeBatchTarget, NativeTarget, PythonTarget


def _emit_target(
    program: ModelProgram,
    target: object,
    options: CompileOptions,
    context: OperationContext,
    stage: Path,
    identity: str,
    reporter: _CompilationReporter,
) -> ArtifactDraft:
    """按明确目标分发文件生成，原生目标额外构建扩展；不绑定运行实例。"""
    from fly_ruler_core import backends, targets

    if isinstance(target, NativeTarget | NativeBatchTarget):
        return _emit_native(
            program, target, options, context, stage, identity, reporter
        )
    if isinstance(target, PythonTarget):
        backend = target.backend
    elif target is targets.numpy:
        backend = backends.numpy
    elif target is targets.jax:
        backend = backends.jax
    elif target is targets.casadi:
        backend = backends.casadi
    else:
        raise TypeError(f"Unsupported generation target: {target!r}")
    return backend.create_codegen().emit(program, stage, options=options)


def _emit_native(
    program: ModelProgram,
    target: NativeTarget | NativeBatchTarget,
    options: CompileOptions,
    context: OperationContext,
    stage: Path,
    identity: str,
    reporter: _CompilationReporter,
) -> ArtifactDraft:
    """从准备模型生成 C 与包装工程并执行本机构建，交付可发布文件草稿。"""
    from fly_ruler_core.codegen.casadi.builder import _build_native_module
    from fly_ruler_core.codegen.casadi.native import (
        _generate_native_code,
        _native_module_name,
        _native_target_name,
    )
    from fly_ruler_core.codegen.python.analysis import _analyze_plan
    from fly_ruler_core.codegen.python.generator import _PythonModuleGenerator

    analysis = _analyze_plan(
        program.plan,
        "casadi",
        resource_map=program.resources,
        prune_unused=options.prune_unused,
        assets=program.assets,
    )
    _validate_requirements(analysis.operator_requirements, codegen=True)
    generator: _PythonModuleGenerator = _PythonModuleGenerator(
        "casadi", casadi=options.casadi, block_paths=tuple(program.plan.block_programs)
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
    module_name = _native_module_name(identity, _native_target_name(target))
    source = stage / "native" / "src"
    _generate_native_code(
        graph,
        program.description,
        program.settings,
        target,
        source,
        module_name,
        reporter,
        plan=program.plan,
        analysis=analysis,
        options=options,
    )
    module = _build_native_module(
        source,
        stage / "native" / "build",
        target,
        output_dir=stage / "native",
        configure_log=stage / "configure.log",
        build_log=stage / "build.log",
        reporter=reporter,
        context=context,
    )
    files = {
        ArtifactFile.NATIVE_MODULE: module,
        ArtifactFile.GENERATED_C_SOURCE: source / "combined.c",
        ArtifactFile.GENERATED_C_UNITS: source / "c_units.zip",
        ArtifactFile.GENERATED_C_HEADER: source / "combined.h",
        ArtifactFile.WRAPPER_SOURCE: source / "wrapper.cpp",
        ArtifactFile.CMAKE_PROJECT: source / "CMakeLists.txt",
        ArtifactFile.DEPLOYMENT_INFO: source / "model_info.json",
        ArtifactFile.CONFIGURE_LOG: stage / "configure.log",
        ArtifactFile.BUILD_LOG: stage / "build.log",
    }
    descriptor = source / "resources" / "native_resources.json"
    if descriptor.is_file():
        files[ArtifactFile.NATIVE_RESOURCE_DESCRIPTION] = descriptor
        files[ArtifactFile.NATIVE_RESOURCE_BUILD] = source / "native_resources.zip"
        package = descriptor.with_name("native_resources.npz")
        if package.is_file():
            files[ArtifactFile.NATIVE_RESOURCES] = package
    decisions = (
        ()
        if analysis.casadi is None
        else analysis.casadi.finish([q.block_path for q in analysis.jacobian_plans])
    )
    from fly_ruler_core.artifacts.target import _execution_metadata

    return ArtifactDraft(
        files,
        {
            "execution": _execution_metadata(
                program,
                backend="numpy",
                batch_size=target.batch_size
                if isinstance(target, NativeBatchTarget)
                else None,
                observe_available=graph.observe is not None,
            ),
            "module_name": module_name,
            "observe_available": graph.observe is not None,
            "operators": [item.metadata() for item in analysis.operator_requirements],
            "casadi_blocks": [d.details() for d in decisions],
        },
    )
