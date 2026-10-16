from __future__ import annotations

import importlib.metadata
import platform
import sys
import sysconfig
import tempfile
import warnings
from contextlib import nullcontext
from dataclasses import dataclass, field, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Literal, TypeVar, cast, overload

from .._core import PyCompiledPlan, PyCompiler, PyIrBuilder
from .._paths import copy_file, filesystem_path
from ..artifacts import (
    Artifact,
    ArtifactCachePolicy,
    ArtifactFile,
    ArtifactInfo,
    CodegenProject,
)
from ..artifacts.io import read_model
from ..artifacts.store import ProgramArtifactSpec, _ArtifactStore
from ..backend_spec import Backend, BackendGenerator
from ..backends import _configured_casadi, _configured_torch
from ..backends import casadi as casadi_backend
from ..backends import jax as jax_backend
from ..backends import numpy as numpy_backend
from ..basic import SO3Integrator
from ..casadi_options import CasadiOptions
from ..codegen import BackendProgram
from ..codegen.assets import AssetManifest
from ..codegen.casadi.blocks import BlockDecision
from ..codegen.python.analysis import _PythonPlanAnalysis
from ..ops import _CallRequirement, _requirements, _validate_requirements
from ..progress import CompilationReport, CompilationVerbosity, _CompilationReporter
from ..runtime.backend import JaxArray, NumpyArray, TorchArray
from ..runtime.batch import BatchModel
from ..runtime.functions import CasadiFunctionSet, RuntimeFunctions
from ..runtime.model import (
    CasadiModel,
    CompiledModel,
    ModelDescription,
    ModelInspection,
    NativeModel,
    NumericalSettings,
    TargetKind,
    TargetProvenance,
    TorchModel,
)
from ..runtime.optimization import optimization_report
from ..targets import (
    CppTarget,
    NativeBatchTarget,
    NativeTarget,
    Px4Target,
    PythonTarget,
    TorchTarget,
    _BuiltinTarget,
    casadi,
    jax,
    numpy,
)
from .program_loading import restore_program

ArrayT = TypeVar("ArrayT")

type PythonTargetValue[ArrayT] = (
    _BuiltinTarget[Literal["numpy"]]
    | _BuiltinTarget[Literal["jax"]]
    | _BuiltinTarget[Literal["casadi"]]
    | PythonTarget[ArrayT]
)


@dataclass(frozen=True)
class _ProgramBuild[ArrayT]:
    program: BackendProgram[ArrayT]
    description: ModelDescription
    inspect: ModelInspection
    settings: NumericalSettings
    artifact: Artifact | None
    report: CompilationReport


@dataclass(frozen=True)
class _NativeBuild:
    functions: RuntimeFunctions[NumpyArray]
    artifact: Artifact | None
    runtime_files: dict[ArtifactFile, Path]
    owner: TemporaryDirectory[str] | None
    report: CompilationReport


@dataclass(frozen=True)
class CompilerSpec:
    """控制数值积分、artifact 目录、缓存与编译报告的设置。

    Args:
        integrator: 连续状态的积分方法名称，默认为 `"euler"`。
        so3_integrator: SO(3) 状态的积分方法，默认为 `"rkmk"`。
        dt: 离散化步长，单位为秒，默认为 `0.01`。
        artifact_dir: 持久化产物的根目录，默认为 `build/flyruler`。
        cache_policy: 产物缓存策略，默认为 `"reuse"`。
        verbosity: 编译报告级别，默认为 `"quiet"`。
        color: 编译报告是否使用颜色，默认为 `True`。
        prune_unused: 是否裁切不参与执行结果的依赖，默认为 `True`。
        casadi: CasADi Block 的 auto/mx/sx 策略与精确路径覆盖。
    """

    integrator: str = "euler"
    """连续状态的积分方法名称。"""
    so3_integrator: SO3Integrator = "rkmk"
    """SO(3) 状态的积分方法。"""
    dt: float = 0.01
    """离散化步长，单位为秒。"""
    artifact_dir: Path = field(default_factory=lambda: Path("build/flyruler"))
    """持久化产物的根目录。"""
    cache_policy: ArtifactCachePolicy = "reuse"
    """产物缓存策略：复用、重建、只读或关闭。"""
    verbosity: CompilationVerbosity = "quiet"
    """编译报告级别。"""
    color: bool = True
    """编译报告是否使用颜色。"""

    casadi: CasadiOptions = field(default_factory=CasadiOptions)
    """CasADi Block 表示策略；只影响 CasADi 及其派生 C/native。"""

    prune_unused: bool = True
    """启用依赖可达性裁切；关闭时保留全部 FlyRuler 计算。"""

    def __post_init__(self) -> None:
        if not isinstance(self.casadi, CasadiOptions):
            raise TypeError("CompilerSpec.casadi must be CasadiOptions")
        if not isinstance(self.prune_unused, bool):
            raise TypeError("CompilerSpec.prune_unused must be a bool.")
        if self.so3_integrator not in ("rkmk", "projected"):
            raise ValueError(
                "CompilerSpec.so3_integrator must be 'rkmk' or 'projected'."
            )
        if self.cache_policy not in ("reuse", "rebuild", "readonly", "off"):
            raise ValueError(f"Unsupported cache policy: {self.cache_policy!r}")
        if self.verbosity not in ("quiet", "summary", "detailed", "debug"):
            raise ValueError(f"Unsupported verbosity: {self.verbosity!r}")
        if not isinstance(self.color, bool):
            raise TypeError("CompilerSpec.color must be a bool.")


class Compiler:
    """将已构建的系统 IR 编译、转换、导出或重新加载为运行模型。

    Args:
        spec: 编译、缓存和报告设置；省略时使用 `CompilerSpec()`。
    """

    def __init__(self, spec: CompilerSpec | None = None):
        """创建编译器。

        Args:
            spec: 编译、缓存和报告设置；省略时使用默认 `CompilerSpec`。
        """
        self.spec = spec or CompilerSpec()
        """该编译器使用的不可变设置。"""

    @overload
    def compile(
        self, source: PyIrBuilder, *, target: _BuiltinTarget[Literal["numpy"]]
    ) -> CompiledModel[NumpyArray]: ...

    @overload
    def compile(
        self, source: PyIrBuilder, *, target: _BuiltinTarget[Literal["jax"]]
    ) -> CompiledModel[JaxArray]: ...

    @overload
    def compile(
        self, source: PyIrBuilder, *, target: _BuiltinTarget[Literal["casadi"]] = casadi
    ) -> CasadiModel: ...

    @overload
    def compile(
        self, source: PyIrBuilder, *, target: PythonTarget[ArrayT]
    ) -> CompiledModel[ArrayT]: ...

    @overload
    def compile(self, source: PyIrBuilder, *, target: TorchTarget) -> TorchModel: ...

    @overload
    def compile(self, source: PyIrBuilder, *, target: NativeTarget) -> NativeModel: ...

    @overload
    def compile(
        self, source: PyIrBuilder, *, target: NativeBatchTarget
    ) -> BatchModel[NumpyArray]: ...

    def compile(self, source: PyIrBuilder, *, target: object = casadi) -> object:
        """按指定目标编译系统 IR。

        Args:
            source: `SystemDefinition.build()` 返回的已封口 IR builder。
            target: `fr.targets.numpy`、`jax`、`casadi`、`torch`、自定义 Python 后端，或
                native/native batch 目标；省略时使用 CasADi。PyTorch 的设备和精度
                用 `TorchTarget(device="cuda", dtype="float64")` 指定。

        Returns:
            与目标对应的 `CompiledModel`、`CasadiModel`、`TorchModel`、`NativeModel` 或
            `BatchModel`。

        Note:
            内置 Python 目标用 `fr.targets.numpy`、`fr.targets.jax` 或
            `fr.targets.casadi`；自定义 `Backend` 必须包装为
            `PythonTarget(backend)`。`Backend` 本身不是编译目标。

        Raises:
            TypeError: 目标类型不受支持时抛出。
            ValueError: Rust 编译诊断或后端不支持的模型特性阻止编译时抛出。
        """
        if isinstance(target, TorchTarget):
            return self._compile_torch(source, target)
        if isinstance(target, NativeTarget):
            return self._compile_native(source, target, batch_size=None)
        if isinstance(target, NativeBatchTarget):
            return self._compile_native(source, target, batch_size=target.batch_size)
        if isinstance(target, PythonTarget):
            return self._compile_backend_model(source, target.backend)
        if target is numpy:
            return self._compile_backend_model(source, numpy_backend)
        if target is jax:
            return self._compile_backend_model(source, jax_backend)
        if target is casadi:
            return self._compile_casadi(source)
        raise TypeError(f"Unsupported compiler target: {target!r}")

    def _compile_torch(self, source: PyIrBuilder, target: TorchTarget) -> TorchModel:
        backend = _configured_torch(target.device, target.dtype)
        _ = backend.runtime  # Require the optional dependency before generation.
        build = self._compile_program(source, backend)
        model = TorchModel(
            functions=build.program.runtime_functions,
            _flow_nonzero_fn=build.program.flow_nonzero_fn,
            description=build.description,
            inspect=build.inspect,
            provenance=TargetProvenance(
                TargetKind.PYTHON,
                "torch",
                build.artifact.key if build.artifact else None,
            ),
            settings=build.settings,
            backend=backend,
            artifact=build.artifact,
            compilation_report=build.report,
        )
        return model

    def _compile_backend_model[ArrayT](
        self, source: PyIrBuilder, backend: Backend[ArrayT]
    ) -> CompiledModel[ArrayT]:
        build = self._compile_program(source, backend)
        model = CompiledModel(
            functions=build.program.runtime_functions,
            description=build.description,
            inspect=build.inspect,
            provenance=TargetProvenance(
                TargetKind.PYTHON,
                backend.name,
                build.artifact.key if build.artifact else None,
            ),
            settings=build.settings,
            backend=backend,
            artifact=build.artifact,
        )
        return replace(model, compilation_report=build.report)

    def _compile_casadi(self, source: PyIrBuilder) -> CasadiModel:
        build = self._compile_program(source, casadi_backend)
        if build.program.casadi_functions is None:
            raise RuntimeError("CasADi compiler target produced no CasADi FunctionSet")
        model = CasadiModel(
            functions=build.program.casadi_functions.numeric,
            function_set=build.program.casadi_functions,
            description=build.description,
            inspect=build.inspect,
            provenance=TargetProvenance(
                TargetKind.PYTHON,
                casadi_backend.name,
                build.artifact.key if build.artifact else None,
            ),
            settings=build.settings,
            backend=casadi_backend,
            artifact=build.artifact,
        )
        return replace(model, compilation_report=build.report)

    def _compile_program[ArrayT](
        self, source: PyIrBuilder, backend: Backend[ArrayT]
    ) -> _ProgramBuild[ArrayT]:
        spec = self.spec
        generator = (
            cast(
                BackendGenerator[ArrayT],
                _configured_casadi(
                    spec.casadi, tuple(path for path, _, _ in source.iter_blocks())
                ).create_codegen(),
            )
            if backend is casadi_backend
            else backend.create_codegen()
        )
        reporter = _CompilationReporter(
            "compile", source.name, backend.name, spec.verbosity, spec.color
        )
        reporter.event("declaration", "completed", details=dict(source.build_stats))
        store = _ArtifactStore(spec.artifact_dir)
        artifact_spec = ProgramArtifactSpec(
            backend.name,
            spec.dt,
            spec.integrator,
            spec.so3_integrator,
            spec.prune_unused,
            dict(backend.options),
            spec.casadi,
        )
        artifact: Artifact | None = None
        inspection: ModelInspection | None = None
        location = None
        plan_location = None
        plan = None
        plan_artifact = None
        if spec.cache_policy != "off":
            started = perf_counter()
            reporter.event("cache_lookup", "started")
            plan_location = store.locate_plan(source)
            reporter.event(
                "cache_lookup", "completed", elapsed_seconds=perf_counter() - started
            )
            if spec.cache_policy in ("reuse", "readonly"):
                plan = store.load_plan(plan_location)
            if spec.cache_policy == "readonly" and plan is None:
                raise FileNotFoundError(
                    f"FlyRuler readonly program cache miss: {plan_location.plan_dir}"
                )
            reporter.event("plan", "cache_hit" if plan is not None else "cache_miss")
            if plan is None:
                with store.lock(plan_location.lock_path):
                    if spec.cache_policy == "reuse":
                        plan = store.load_plan(plan_location)
                    if plan is None:
                        started_rust = perf_counter()
                        reporter.event("rust", "started")
                        plan = PyCompiler.compile_from_builder(source)
                        reporter.event(
                            "rust",
                            "completed",
                            elapsed_seconds=perf_counter() - started_rust,
                        )
                        if plan.has_errors:
                            raise ValueError(self._format_compiler_diagnostics(plan))
                        plan_artifact = store.publish_plan(source, plan, plan_location)
            if plan_artifact is None:
                plan_artifact = store.open(
                    plan_location.plan_dir / "manifest.json", expected_kind="plan"
                )
            started = perf_counter()
            reporter.event("program_identity", "started")
            requirements = _requirements(
                plan._operator_calls_json(prune_unused=spec.prune_unused), backend.name
            )
            location = store.locate_program(plan_location, artifact_spec, requirements)
            reporter.event(
                "program_identity",
                "completed",
                elapsed_seconds=perf_counter() - started,
            )
        else:
            started = perf_counter()
            reporter.event("rust", "started")
            plan = PyCompiler.compile_from_builder(source)
            reporter.event(
                "rust", "completed", elapsed_seconds=perf_counter() - started
            )
        if plan.has_errors:
            raise ValueError(self._format_compiler_diagnostics(plan))
        manifest = None if location is None else location.manifest_path
        hit = (
            spec.cache_policy in ("reuse", "readonly")
            and manifest is not None
            and filesystem_path(manifest).is_file()
        )
        if spec.cache_policy == "readonly" and not hit:
            raise FileNotFoundError(f"FlyRuler readonly program cache miss: {manifest}")
        reporter.event(
            "program",
            "cache_hit" if hit else "cache_miss",
            message=str(manifest or "cache off"),
            level="summary",
        )
        lock = (
            store.lock(location.program_dir.parent / f".{location.program_key}.lock")
            if location is not None and not hit
            else nullcontext()
        )
        with lock:
            if (
                manifest is not None
                and spec.cache_policy in ("reuse", "readonly")
                and filesystem_path(manifest).is_file()
            ):
                artifact = store.open(manifest, expected_kind="program")
                assert location is not None
                archive = read_model(artifact, plan=plan, system_ir=location.system_ir)
                inspection = archive.inspection
                restored = restore_program(archive, backend)
                description, program = restored.description, restored.program
                if not hit:
                    reporter.event(
                        "program",
                        "cache_hit",
                        message=str(artifact.path),
                        level="summary",
                    )
            else:
                description = ModelDescription.from_plan(plan, name=source.name)
                started = perf_counter()
                reporter.event("program", "started")
                program = generator.compile(
                    plan,
                    description,
                    dt=spec.dt,
                    integrator=spec.integrator,
                    so3_integrator=spec.so3_integrator,
                    prune_unused=spec.prune_unused,
                )
                reporter.event(
                    "program",
                    "completed",
                    elapsed_seconds=perf_counter() - started,
                    details={"source_bytes": len(program.source_code.encode("utf-8"))},
                )
                if location is not None:
                    assert plan_artifact is not None
                    extra_files = None
                    if backend is casadi_backend:
                        from ..codegen.casadi.persistence import (
                            persist_casadi_function_set,
                        )

                        if program.casadi_functions is None:
                            raise RuntimeError(
                                "CasADi code generation returned no canonical functions"
                            )
                        extra_files = persist_casadi_function_set(
                            program.casadi_functions, location.program_dir
                        )
                    reporter.event("artifact", "started")
                    artifact = store.publish_program(
                        plan=plan,
                        plan_artifact=plan_artifact,
                        source_code=program.source_code,
                        location=location,
                        spec=artifact_spec,
                        extra_files=extra_files,
                        operator_requirements=program._operator_requirements,
                        casadi_block_plan=program._casadi_block_plan,
                    )
                    reporter.event("artifact", "completed", message=str(artifact.path))
        for decision in program._casadi_block_plan:
            reporter.event(
                "casadi_block",
                "completed",
                message=decision.path,
                details=decision.details(),
            )
        optimization = optimization_report(plan, enabled=spec.prune_unused)
        removed_roots = sum(
            entry.total - entry.retained for entry in optimization.entries
        )
        if (
            optimization.enabled
            and removed_roots
            and not (artifact is not None and artifact.cache_hit)
        ):
            warnings.warn(
                f"FlyRuler pruned {len(optimization.removed_branches)} "
                f"unused branches and {removed_roots} entry expression roots; "
                "see model.optimization for details.",
                RuntimeWarning,
                stacklevel=3,
            )
        reporter.event(
            "model",
            "completed",
            details={
                "x": description.spaces["x"].total_size,
                "xd": description.spaces["xd"].total_size,
                "u": description.spaces["u"].total_size,
                "p": description.spaces["p"].total_size,
                "y": description.spaces["y"].total_size,
                "e": description.spaces["effects"].total_size,
            },
        )
        started = perf_counter()
        if inspection is None:
            inspection = ModelInspection(
                raw_plan=plan,
                _analysis=program._analysis,
                _operator_requirements=program._operator_requirements,
                _casadi_block_plan=program._casadi_block_plan,
                system_ir=(
                    location.system_ir
                    if location is not None
                    else store.system_schema(source, include_exprs=True)
                ),
                sources={backend.name: program.source_code},
                assets=AssetManifest.from_plan(plan).arrays(),
            )
        reporter.event(
            "inspection", "completed", elapsed_seconds=perf_counter() - started
        )
        report = reporter.finish(
            details={
                "cache": "hit"
                if artifact is not None and artifact.cache_hit
                else "miss"
                if location
                else "off"
            }
        )
        return _ProgramBuild(
            program=program,
            description=description,
            inspect=inspection,
            settings=NumericalSettings(
                spec.dt,
                spec.integrator,
                spec.so3_integrator,
                spec.prune_unused,
                dict(backend.options),
                spec.casadi,
            ),
            artifact=artifact,
            report=report,
        )

    @staticmethod
    def _format_compiler_diagnostics(plan: PyCompiledPlan) -> str:
        diagnostics = [item for item in plan.diagnostics_list if item.level == "error"]
        return "\n".join(
            [
                "FlyRuler compilation failed:",
                *(
                    f"error[{index}]: {item.message}"
                    for index, item in enumerate(diagnostics, 1)
                ),
            ]
        )

    def _compile_native(
        self,
        source: PyIrBuilder,
        target: NativeTarget | NativeBatchTarget,
        *,
        batch_size: int | None,
    ) -> NativeModel | BatchModel[NumpyArray]:
        build = self._compile_program(source, casadi_backend)
        if build.program.casadi_functions is None:
            raise RuntimeError("Native compilation requires canonical CasADi functions")
        native = self._build_native_program(
            function_set=build.program.casadi_functions,
            plan=build.inspect.raw_plan,
            analysis=build.inspect._analysis,
            description=build.description,
            settings=build.settings,
            upstream=build.artifact,
            target=target,
            operator_requirements=build.inspect._operator_requirements,
            casadi_block_plan=build.inspect._casadi_block_plan,
        )
        inspection = replace(build.inspect, runtime_files=native.runtime_files)
        provenance_kind = (
            TargetKind.NATIVE if batch_size is None else TargetKind.NATIVE_BATCH
        )
        provenance = TargetProvenance(
            provenance_kind,
            "native" if batch_size is None else "native_batch",
            native.artifact.key if native.artifact else None,
            batch_size,
        )
        report = self._combine_reports(build.report, native.report)
        if batch_size is None:
            return replace(
                NativeModel(
                    functions=native.functions,
                    description=build.description,
                    inspect=inspection,
                    provenance=provenance,
                    settings=build.settings,
                    backend=numpy_backend,
                    artifact=native.artifact,
                    _runtime_owner=native.owner,
                ),
                compilation_report=report,
            )
        return replace(
            BatchModel(
                functions=native.functions,
                description=build.description,
                inspect=inspection,
                provenance=provenance,
                settings=build.settings,
                backend=numpy_backend,
                artifact=native.artifact,
                batch_size=batch_size,
                _runtime_owner=native.owner,
            ),
            compilation_report=report,
        )

    @overload
    def convert(self, model: CasadiModel, *, target: NativeTarget) -> NativeModel: ...

    @overload
    def convert(
        self, model: CasadiModel, *, target: NativeBatchTarget
    ) -> BatchModel[NumpyArray]: ...

    def convert(
        self, model: CasadiModel, *, target: NativeTarget | NativeBatchTarget
    ) -> NativeModel | BatchModel[NumpyArray]:
        """把 CasADi 模型编译为 native 标量或批量运行模型。

        Args:
            model: 由 CasADi 目标编译得到的模型。
            target: native 标量或固定批量大小的 native 目标。

        Returns:
            `NativeTarget` 对应 `NativeModel`；`NativeBatchTarget` 对应 `BatchModel`。

        Note:
            转换使用输入 CasADi 模型保存的积分器和 `dt`，不会改用此
            `Compiler` 当前 `spec` 中的数值设置。

        Raises:
            RuntimeError: native 代码生成或本机编译失败时抛出。
            ValueError: 模型包含不支持 native lowering 的资源时抛出。
        """
        return self._convert_native(model, target)

    def _convert_native(
        self, model: CasadiModel, target: NativeTarget | NativeBatchTarget
    ) -> NativeModel | BatchModel[NumpyArray]:
        batch_size = None if isinstance(target, NativeTarget) else target.batch_size
        native = self._build_native_program(
            function_set=model.function_set,
            plan=model.inspect.raw_plan,
            analysis=model.inspect._analysis,
            description=model.description,
            settings=model.settings,
            upstream=model.artifact,
            target=target,
            operator_requirements=model.inspect._operator_requirements,
            casadi_block_plan=model.inspect._casadi_block_plan,
        )
        from ..payloads import _NativePayloads

        assets = model.inspect.assets
        if model.artifact is not None:
            system = (
                model.artifact
                if model.artifact.kind == "bundle"
                else model.artifact.dependency("system")
            )
            if ArtifactFile.ASSETS in system.files:
                assets = _NativePayloads(system.file(ArtifactFile.ASSETS))
        inspection = replace(
            model.inspect,
            runtime_files=native.runtime_files,
            assets=assets,
            _analysis=None,
        )
        provenance = TargetProvenance(
            TargetKind.NATIVE if batch_size is None else TargetKind.NATIVE_BATCH,
            "native" if batch_size is None else "native_batch",
            native.artifact.key if native.artifact else None,
            batch_size,
        )
        report = (
            native.report
            if model.compilation_report is None
            else self._combine_reports(model.compilation_report, native.report)
        )
        if batch_size is None:
            return replace(
                NativeModel(
                    functions=native.functions,
                    description=model.description,
                    inspect=inspection,
                    provenance=provenance,
                    settings=model.settings,
                    backend=numpy_backend,
                    artifact=native.artifact,
                    _runtime_owner=native.owner,
                ),
                compilation_report=report,
            )
        return replace(
            BatchModel(
                functions=native.functions,
                description=model.description,
                inspect=inspection,
                provenance=provenance,
                settings=model.settings,
                backend=numpy_backend,
                artifact=native.artifact,
                batch_size=batch_size,
                _runtime_owner=native.owner,
            ),
            compilation_report=report,
        )

    @staticmethod
    def _combine_reports(
        first: CompilationReport, second: CompilationReport
    ) -> CompilationReport:
        return CompilationReport(
            operation="compile",
            name=first.name,
            target=second.target,
            total_seconds=first.total_seconds + second.total_seconds,
            events=first.events + second.events,
        )

    def _build_native_program(
        self,
        *,
        function_set: CasadiFunctionSet,
        plan: PyCompiledPlan,
        description: ModelDescription,
        settings: NumericalSettings,
        upstream: Artifact | None,
        target: NativeTarget | NativeBatchTarget,
        operator_requirements: tuple[_CallRequirement, ...],
        casadi_block_plan: tuple[BlockDecision, ...],
        analysis: _PythonPlanAnalysis | None,
    ) -> _NativeBuild:
        import pybind11

        from ..codegen.casadi.builder import build_native_module, native_toolchain_info
        from ..codegen.casadi.native import (
            generate_native_code,
            native_module_name,
            native_target_batch_size,
            native_target_name,
            native_target_num_threads,
        )
        from ..codegen.casadi.persistence import casadi_function_serializations
        from ..runtime.native import load_native_functions

        _validate_requirements(operator_requirements, codegen=True)
        spec = self.spec
        mode = native_target_name(target)
        batch_size = native_target_batch_size(target)
        num_threads = native_target_num_threads(target)
        build_type = target.build_type
        reporter = _CompilationReporter(
            "compile", description.name, mode, spec.verbosity, spec.color
        )
        store = _ArtifactStore(spec.artifact_dir)
        template_root = Path(__file__).resolve().parent.parent / "codegen" / "casadi"
        template_paths = tuple(
            sorted(
                path
                for path in template_root.rglob("*")
                if path.is_file()
                and path.suffix
                in (".py", ".jinja2", ".c", ".cpp", ".h", ".hpp", ".cmake")
            )
        )
        upstream_key = (
            upstream.key
            if upstream is not None
            else store.content_key(casadi_function_serializations(function_set))
        )
        toolchain = native_toolchain_info(target.build)
        native_key = store.content_key(
            {
                **(
                    {"operators": [item.metadata() for item in operator_requirements]}
                    if operator_requirements
                    else {}
                ),
                "program": upstream_key,
                "target": mode,
                "resource_mode": target.resource_mode,
                "denormal_mode": target.denormal_mode,
                "resource_abi_version": 1,
                "observe_available": function_set.observe is not None,
                "batch_size": batch_size,
                "num_threads": num_threads,
                "build_type": build_type,
                "dt": settings.dt,
                "integrator": settings.integrator,
                "so3_integrator": settings.so3_integrator,
                "prune_unused": settings.prune_unused,
                "casadi_options": settings.casadi._metadata(),
                "python_abi": sys.implementation.cache_tag,
                "platform": platform.system(),
                "machine": platform.machine(),
                "casadi": importlib.metadata.version("casadi"),
                "pybind11": pybind11.__version__,
                "toolchain": toolchain,
            },
            template_paths,
        )
        module_name = native_module_name(native_key, mode)
        dependencies: dict[str, Artifact] = (
            {upstream.kind: upstream} if upstream is not None else {}
        )

        import numpy as np

        def load(
            module_path: Path,
            artifact: Artifact | None,
            owner: TemporaryDirectory[str] | None,
        ) -> _NativeBuild:
            runtime_files = (
                {ArtifactFile.NATIVE_MODULE: module_path}
                if artifact is None
                else dict(artifact.files)
            )
            if artifact is None:
                runtime_files[ArtifactFile.MODEL_INFO] = (
                    module_path.parent / "model_info.json"
                )
                resources = module_path.parent / "resources"
                descriptor = resources / "native_resources.json"
                if descriptor.is_file():
                    runtime_files[ArtifactFile.NATIVE_RESOURCE_DESCRIPTION] = descriptor
                    package = resources / "native_resources.npz"
                    if package.is_file():
                        runtime_files[ArtifactFile.NATIVE_RESOURCES] = package
            native_defaults_fn = None
            if function_set.numeric.default_p_fn is not None:
                defaults = np.asarray(
                    function_set.numeric.default_p_fn(), dtype=np.float64
                ).reshape(-1)

                def native_defaults() -> NumpyArray:
                    return defaults.copy()

                native_defaults_fn = native_defaults
            functions = load_native_functions(
                module_path,
                description,
                batch_size=(None if isinstance(target, NativeTarget) else batch_size),
                default_p_fn=native_defaults_fn,
                observe_available=function_set.observe is not None,
                resource_abi=1
                if ArtifactFile.NATIVE_RESOURCE_DESCRIPTION in runtime_files
                else 0,
                resource_path=runtime_files.get(ArtifactFile.NATIVE_RESOURCES),
            )
            return _NativeBuild(
                functions,
                artifact,
                runtime_files,
                owner,
                reporter.finish(
                    details={
                        "cache": "hit"
                        if artifact and artifact.cache_hit
                        else "miss"
                        if artifact
                        else "off"
                    }
                ),
            )

        if spec.cache_policy == "off":
            temporary = tempfile.TemporaryDirectory(prefix="flyruler-native-")
            source_dir = Path(temporary.name) / "src"
            build_dir = Path(temporary.name) / "build"
            generate_native_code(
                function_set,
                description,
                settings,
                target,
                source_dir,
                module_name,
                reporter,
                plan=plan,
                analysis=analysis,
            )
            module_path = build_native_module(
                source_dir, build_dir, target, reporter=reporter
            )
            return load(module_path, None, temporary)

        native_dir = store.locate(
            description.name, "native", native_key, upstream=upstream
        )
        target_dir = native_dir.parent
        manifest_path = native_dir / "manifest.json"
        if (
            spec.cache_policy in ("reuse", "readonly")
            and filesystem_path(manifest_path).is_file()
        ):
            artifact = store.open(manifest_path, expected_kind="native")
            stored_config = artifact.metadata.get("config")
            if (
                not isinstance(stored_config, dict)
                or stored_config.get("target") != mode
            ):
                raise ValueError(f"Native target ABI mismatch in {manifest_path}")
            return load(artifact.file(ArtifactFile.NATIVE_MODULE), artifact, None)
        if spec.cache_policy == "readonly":
            raise FileNotFoundError(
                f"FlyRuler readonly native cache miss: {manifest_path}"
            )
        filesystem_path(target_dir).mkdir(parents=True, exist_ok=True)
        with store.lock(target_dir / f".{native_key}.lock"):
            if (
                spec.cache_policy == "reuse"
                and filesystem_path(manifest_path).is_file()
            ):
                artifact = store.open(manifest_path, expected_kind="native")
                return load(artifact.file(ArtifactFile.NATIVE_MODULE), artifact, None)
            with store.building(native_dir) as stage_dir:
                source_dir = stage_dir / "src"
                build_dir = stage_dir / "build"
                generate_native_code(
                    function_set,
                    description,
                    settings,
                    target,
                    source_dir,
                    module_name,
                    reporter,
                    plan=plan,
                    analysis=analysis,
                )
                built_module = build_native_module(
                    source_dir,
                    build_dir,
                    target,
                    configure_log=stage_dir / "configure.log",
                    build_log=stage_dir / "build.log",
                    reporter=reporter,
                    output_dir=stage_dir,
                )
                stored_module = built_module
                files = {
                    ArtifactFile.NATIVE_MODULE: stored_module,
                    ArtifactFile.GENERATED_C_SOURCE: source_dir / "combined.c",
                    ArtifactFile.GENERATED_C_UNITS: source_dir / "c_units.zip",
                    ArtifactFile.GENERATED_C_HEADER: source_dir / "combined.h",
                    ArtifactFile.WRAPPER_SOURCE: source_dir / "wrapper.cpp",
                    ArtifactFile.CMAKE_PROJECT: source_dir / "CMakeLists.txt",
                    ArtifactFile.MODEL_INFO: source_dir / "model_info.json",
                    ArtifactFile.CONFIGURE_LOG: stage_dir / "configure.log",
                    ArtifactFile.BUILD_LOG: stage_dir / "build.log",
                }
                # Only runtime inputs belong beside the module; build adapters/raw
                # embedded data stay in src and the existing reconstruction archive.
                for resource_name in ("native_resources.json", "native_resources.npz"):
                    resource = source_dir / "resources" / resource_name
                    if filesystem_path(resource).is_file():
                        copy_file(
                            resource,
                            stage_dir / "resources" / resource_name,
                            stage="publish_native_resources",
                        )
                descriptor = stage_dir / "resources" / "native_resources.json"
                if filesystem_path(descriptor).is_file():
                    files[ArtifactFile.NATIVE_RESOURCE_DESCRIPTION] = descriptor
                    files[ArtifactFile.NATIVE_RESOURCE_BUILD] = (
                        source_dir / "native_resources.zip"
                    )
                    package = descriptor.parent / "native_resources.npz"
                    if filesystem_path(package).is_file():
                        files[ArtifactFile.NATIVE_RESOURCES] = package
                store.publish(
                    stage_dir,
                    kind="native",
                    key=native_key,
                    metadata={
                        **(
                            {
                                "operators": [
                                    item.metadata() for item in operator_requirements
                                ]
                            }
                            if operator_requirements
                            else {}
                        ),
                        "casadi_blocks": [
                            decision.details() for decision in casadi_block_plan
                        ],
                        "module_name": module_name,
                        "backend": "numpy",
                        "observe_available": function_set.observe is not None,
                        "target": mode,
                        "denormal_mode": target.denormal_mode,
                        "batch_size": (
                            batch_size
                            if isinstance(target, NativeBatchTarget)
                            else None
                        ),
                        "dt": settings.dt,
                        "integrator": settings.integrator,
                        "so3_integrator": settings.so3_integrator,
                        "prune_unused": settings.prune_unused,
                        "casadi_options": settings.casadi._metadata(),
                        "platform": platform.system(),
                        "machine": platform.machine(),
                        "python_abi": sysconfig.get_config_var("SOABI"),
                        "config": {
                            "target": mode,
                            "resource_mode": target.resource_mode,
                            "denormal_mode": target.denormal_mode,
                            "batch_size": batch_size,
                            "num_threads": num_threads,
                            "build_type": build_type,
                            "dt": settings.dt,
                            "integrator": settings.integrator,
                            "so3_integrator": settings.so3_integrator,
                            "prune_unused": settings.prune_unused,
                            "casadi_options": settings.casadi._metadata(),
                        },
                        "toolchain": {
                            "casadi": importlib.metadata.version("casadi"),
                            "pybind11": pybind11.__version__,
                            "python_abi": sysconfig.get_config_var("SOABI"),
                            "platform": platform.system(),
                            "machine": platform.machine(),
                            **toolchain,
                        },
                    },
                    dependencies=dependencies,
                    files=files,
                )
            artifact = store.open(native_dir, expected_kind="native", cache_hit=False)
            stored_module = artifact.file(ArtifactFile.NATIVE_MODULE)
        return load(stored_module, artifact, None)

    def export(
        self,
        source: PyIrBuilder | CasadiModel,
        *,
        target: CppTarget | Px4Target,
        output_dir: Path,
        overwrite: bool = False,
    ) -> CodegenProject:
        """从 IR 或 CasADi 模型生成独立 C++ 或 PX4 工程。

        相同模型、工程名与目标选项可复用同一工程缓存；`output_dir` 是交付位置，
        不参与内容键。PX4 的 README 与返回的构建提示会按本次输出位置生成。

        Args:
            source: 已构建系统 IR，或先前编译的 CasADi 模型。
            target: `CppTarget` 或 `Px4Target`。
            output_dir: 工程输出目录。
            overwrite: 是否替换已存在的输出目录，默认为 `False`。

        Returns:
            工程目录、artifact 来源与构建提示。

        Raises:
            FileExistsError: 目标目录非空且 `overwrite=False` 时抛出；不存在或空目录可
                直接使用。
            FileNotFoundError: 只读缓存策略下项目缓存缺失时抛出。
            RuntimeError: CasADi lowering 或工程生成失败时抛出。
        """
        from ..codegen.casadi.project import codegen_project

        if isinstance(source, PyIrBuilder):
            build = self._compile_program(source, casadi_backend)
            function_set = build.program.casadi_functions
            if function_set is None:
                raise RuntimeError("CasADi export requires canonical CasADi functions")
            description = build.description
            settings = build.settings
            upstream = build.artifact
            plan = build.inspect.raw_plan
            operator_requirements = build.inspect._operator_requirements
            casadi_block_plan = build.inspect._casadi_block_plan
            analysis = build.inspect._analysis
        else:
            plan = source.inspect.raw_plan
            operator_requirements = source.inspect._operator_requirements
            casadi_block_plan = source.inspect._casadi_block_plan
            analysis = source.inspect._analysis
            function_set = source.function_set
            description = source.description
            settings = source.settings
            upstream = source.artifact
        return codegen_project(
            function_set,
            description,
            settings,
            upstream,
            target,
            output_dir,
            operator_requirements=operator_requirements,
            casadi_block_plan=casadi_block_plan,
            overwrite=overwrite,
            artifact_dir=self.spec.artifact_dir,
            plan=plan,
            analysis=analysis,
            cache_policy=self.spec.cache_policy,
            verbosity=self.spec.verbosity,
            color=self.spec.color,
        )

    def save(
        self,
        model: CompiledModel[ArrayT] | BatchModel[ArrayT],
        *,
        output_dir: str | Path,
        overwrite: bool = False,
    ) -> Artifact:
        """将已编译模型及其依赖保存为可重新加载的 artifact。

        Args:
            model: Python、CasADi、native 标量或 native batch 编译模型。
            output_dir: artifact 输出目录。
            overwrite: 是否替换非空输出目录，默认为 `False`；不存在或空目录可以使用。

        Returns:
            已验证的模型 artifact。

        Raises:
            FileExistsError: 输出目录非空且 `overwrite=False` 时抛出。
        """
        from ..artifacts.io import save_model

        return save_model(model, output_dir, overwrite=overwrite)

    @staticmethod
    def inspect(path: str | Path) -> ArtifactInfo:
        """读取 artifact 清单并返回其公开索引信息。

        Args:
            path: artifact 目录或清单文件路径。

        Returns:
            artifact kind、key、目标、后端和数值设置等索引信息。

        Raises:
            FileNotFoundError: 清单不存在时抛出。
            ValueError: 清单格式、schema、数值设置或校验和无效时抛出。
        """
        from ..artifacts.io import inspect_artifact

        return inspect_artifact(path)

    @staticmethod
    @overload
    def load(
        path: str | Path, *, target: _BuiltinTarget[Literal["numpy"]]
    ) -> CompiledModel[NumpyArray]: ...
    @staticmethod
    @overload
    def load(
        path: str | Path, *, target: _BuiltinTarget[Literal["jax"]]
    ) -> CompiledModel[JaxArray]: ...
    @staticmethod
    @overload
    def load(
        path: str | Path, *, target: _BuiltinTarget[Literal["casadi"]]
    ) -> CasadiModel: ...
    @staticmethod
    @overload
    def load(
        path: str | Path, *, target: PythonTarget[ArrayT]
    ) -> CompiledModel[ArrayT]: ...
    @staticmethod
    @overload
    def load(
        path: str | Path, *, target: TorchTarget
    ) -> TorchModel | BatchModel[TorchArray]: ...
    @staticmethod
    @overload
    def load(path: str | Path, *, target: NativeTarget) -> NativeModel: ...
    @staticmethod
    @overload
    def load(
        path: str | Path, *, target: NativeBatchTarget
    ) -> BatchModel[NumpyArray]: ...
    @staticmethod
    def load(
        path: str | Path,
        *,
        target: _BuiltinTarget[Literal["numpy"]]
        | _BuiltinTarget[Literal["jax"]]
        | _BuiltinTarget[Literal["casadi"]]
        | TorchTarget
        | PythonTarget[ArrayT]
        | NativeTarget
        | NativeBatchTarget,
    ) -> (
        CompiledModel[NumpyArray]
        | CompiledModel[JaxArray]
        | TorchModel
        | BatchModel[TorchArray]
        | CasadiModel
        | NativeModel
        | BatchModel[NumpyArray]
        | CompiledModel[ArrayT]
    ):
        """按指定后端从已保存模型 artifact 恢复运行模型。

        Args:
            path: 模型 artifact 目录或清单路径。
            target: Python 数值后端、`TorchTarget`、native 标量或批量目标。

        Returns:
            与目标对应的 `CompiledModel`、`CasadiModel`、`TorchModel`、`NativeModel` 或
            `BatchModel`。

        Note:
            `target` 必须显式指定。模型设置从 artifact 读取，当前 `CompilerSpec`
            不覆盖保存的积分器或步长；此方法恢复保存的运行产物，不重新编译声明。
            PyTorch 目标的设备和精度须与保存时一致；保存的批量视图会恢复原批大小。

        Raises:
            FileNotFoundError: artifact 清单或其引用文件缺失时抛出。
            ValueError: artifact schema、内容、保存目标或当前请求目标不匹配时抛出。
            TypeError: `target` 不是受支持的目标类型时抛出。
        """
        from .model_loading import load_model

        return load_model(path, target=target)
