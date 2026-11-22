"""生成目标文件并组织本机构建，不绑定数值执行资源。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from fly_ruler_core.artifacts._contracts import _validate_target
from fly_ruler_core.artifacts._publication import (
    _model_metadata,
    _staged_output,
    _write_model,
)
from fly_ruler_core.artifacts.codec import _target_description
from fly_ruler_core.artifacts.optimization import OptimizationReport
from fly_ruler_core.artifacts.store import _ArtifactStore
from fly_ruler_core.artifacts.target import (
    _TARGET_PROGRAM_VERSION,
    TargetDescription,
    _entry_contracts,
    _target_metadata,
)
from fly_ruler_core.artifacts.types import Artifact, ArtifactDraft, ArtifactFile
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.operation import (
    CompilationReport,
    OperationContext,
    _CompilationReporter,
)
from fly_ruler_core.operators._requirements import _validate_requirements
from fly_ruler_core.targets import NativeBatchTarget, NativeTarget, PythonTarget

from ._cmake import _NativeConfiguration, _resolve_native_configuration
from ._identity import _target_inputs


def _emit_target(
    program: ModelProgram,
    target: object,
    options: CompileOptions,
    context: OperationContext,
    stage: Path,
    identity: str,
    reporter: _CompilationReporter,
    configuration: _NativeConfiguration | None,
) -> ArtifactDraft:
    """按明确目标分发文件生成，原生目标额外构建扩展；不绑定运行实例。"""
    from fly_ruler_core import backends, targets

    if isinstance(target, NativeTarget | NativeBatchTarget):
        assert configuration is not None
        return _emit_native(
            program, target, options, context, stage, identity, reporter, configuration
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
    configuration: _NativeConfiguration,
) -> ArtifactDraft:
    """从准备模型生成 C 与包装工程并执行本机构建，交付可发布文件草稿。"""
    from fly_ruler_core.codegen.casadi.native import (
        _generate_native_code,
        _native_module_name,
        _native_target_name,
    )
    from fly_ruler_core.codegen.python.analysis import _analyze_plan
    from fly_ruler_core.codegen.python.generator import _PythonModuleGenerator

    from ._native import _build_native_module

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
        program.layout,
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
        program.layout,
        program.settings,
        target,
        source,
        module_name,
        reporter,
        identity=identity,
        plan=program.plan,
        analysis=analysis,
        options=options,
    )
    module, cache = _build_native_module(
        source,
        stage / "native" / "build",
        target,
        output_dir=stage / "native",
        configure_log=stage / "configure.log",
        build_log=stage / "build.log",
        reporter=reporter,
        context=context,
        configuration=configuration,
    )
    files = {
        ArtifactFile.NATIVE_MODULE: module,
        ArtifactFile.GENERATED_C_SOURCE: source / "combined.c",
        ArtifactFile.GENERATED_C_UNITS: source / "c_units.zip",
        ArtifactFile.GENERATED_C_HEADER: source / "combined.h",
        ArtifactFile.WRAPPER_SOURCE: source / "wrapper.cpp",
        ArtifactFile.CMAKE_PROJECT: source / "CMakeLists.txt",
        ArtifactFile.CONFIGURE_LOG: stage / "configure.log",
        ArtifactFile.BUILD_LOG: stage / "build.log",
    }
    descriptor = source / "resources" / f"n_{identity}" / "native_resources.json"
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
    return ArtifactDraft(
        files,
        _entry_contracts(
            program,
            backend="numpy",
            batch_size=target.batch_size
            if isinstance(target, NativeBatchTarget)
            else None,
            observe_available=graph.observe is not None,
        ),
        analysis.operator_requirements,
        decisions,
        native_build={
            "configure_args": list(configuration.args),
            "owned_args": list(configuration.owned_args),
            "build_type": target.build_type,
            "effective": cache,
        },
        module_name=module_name,
    )


def _publish_target(
    program: ModelProgram,
    target: object,
    options: CompileOptions,
    emit: Callable[
        [Path, str, _CompilationReporter, _NativeConfiguration | None], ArtifactDraft
    ],
    context: OperationContext,
) -> tuple[Artifact, TargetDescription, CompilationReport | None]:
    """发布一个闭合目标，仅在缓存未命中时调用发射函数。"""

    owner: TemporaryDirectory[str] | None = None
    if context.store is None:
        owner = TemporaryDirectory(prefix="flyruler-target-")
        root = Path(owner.name)
    else:
        root = context.store
    store = _ArtifactStore(root)
    started_at = perf_counter()
    configuration = (
        _resolve_native_configuration(target.build, target.build_type)
        if isinstance(target, NativeTarget | NativeBatchTarget)
        else None
    )
    probe_seconds = perf_counter() - started_at
    inputs = _target_inputs(program, target, options, configuration)
    provenance = {**inputs.history, "casadi_options": options.casadi._metadata()}
    model_metadata = _model_metadata(program)
    header = {
        **model_metadata,
        **inputs.platform_metadata(),
        "target_program_version": _TARGET_PROGRAM_VERSION,
    }
    key = store.content_key(
        {
            **header,
            **provenance,
            "prune_unused": options.prune_unused,
            "operators": inputs.operator_fingerprint,
        },
        inputs.fingerprints,
    )
    destination = store.locate(program.name, "target-program", key)
    reporter = _CompilationReporter(
        "compile",
        program.name,
        inputs.backend if inputs.kind.value == "python" else inputs.kind.value,
        context.verbosity,
        context.color,
    )

    reporter.started_at = started_at
    if configuration is not None:
        reporter.event(
            "toolchain",
            "completed",
            elapsed_seconds=probe_seconds,
            message=configuration.cmake,
            level="detailed",
        )

    def cached_report() -> CompilationReport:
        """记录本次缓存查询的事件和耗时，不重放原生成操作。"""
        reporter.event(
            "program", "cache_hit", message=str(destination), level="summary"
        )
        return reporter.finish(details={"cache": "hit"})

    cached = _cache_entry(store, destination, "target-program", context, reporter)
    if cached is not None:
        return (
            cached,
            _target_description(cached, program),
            cached_report(),
        )
    if context.cache == "readonly":
        raise FileNotFoundError(f"FlyRuler readonly target cache miss: {destination}")
    with store.lock(destination.parent / f".{key}.lock"):
        cached = _cache_entry(store, destination, "target-program", context, reporter)
        if cached is not None:
            return (
                cached,
                _target_description(cached, program),
                cached_report(),
            )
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
                    name: program.layout.spaces[name].total_size
                    for name in ("x", "u", "effects")
                },
            )
            draft = emit(stage, key, reporter, configuration)
            reporter.event("program", "completed")
            reporter.event("artifact", "started")
            description = TargetDescription(
                kind=inputs.kind,
                backend=inputs.backend,
                key=key,
                optimization=OptimizationReport._from_analysis(
                    program.analysis, enabled=options.prune_unused
                ),
                batch_size=inputs.native.batch_size if inputs.native else None,
                backend_options=inputs.options,
                native_options=inputs.native,
                abi=inputs.abi,
                entries=draft.entries,
                block_decisions=draft.block_decisions,
                operator_requirements=draft.operator_requirements,
            )
            _validate_target(program, description)
            target_fields = {
                **provenance,
                **_target_metadata(description, program_key=program.program_key),
            }
            if draft.native_build is not None:
                target_fields.update(
                    native_build=dict(draft.native_build), module_name=draft.module_name
                )
            files = _write_model(
                program,
                stage,
                generated=description,
                target_fields=target_fields,
                binds_operators=ArtifactFile.BACKEND_SOURCE in draft.files
                and ArtifactFile.CASADI_FUNCTION_GRAPH not in draft.files,
            )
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
                metadata={**model_metadata, **target_fields},
                dependencies={},
                files=files,
            )
        artifact = store.open(
            destination, expected_kind="target-program", cache_hit=False
        )
    reporter.event("artifact", "completed", message=str(destination))
    if draft.report is not None:
        reporter.events.extend(e for e in draft.report.events if e.stage != "total")
    return (
        replace(artifact, _owner=owner),
        description,
        reporter.finish(details={"cache": "miss"}),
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
