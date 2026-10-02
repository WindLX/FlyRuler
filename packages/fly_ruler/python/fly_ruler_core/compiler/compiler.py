from __future__ import annotations

import importlib.metadata
import platform
import shutil
import sys
import sysconfig
import tempfile
from dataclasses import dataclass, field, replace
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import Literal, TypeVar, cast, overload

from .._core import PyCompiledPlan, PyCompiler, PyIrBuilder
from ..artifacts import (
    Artifact,
    ArtifactCachePolicy,
    ArtifactFile,
    ArtifactInfo,
    CodegenProject,
)
from ..artifacts.store import ProgramArtifactSpec, _ArtifactStore
from ..backend_spec import Backend
from ..backends import casadi as casadi_backend
from ..backends import jax as jax_backend
from ..backends import numpy as numpy_backend
from ..basic import SO3Integrator
from ..codegen import BackendProgram
from ..payloads import PAYLOADS
from ..progress import CompilationReport, CompilationVerbosity, _CompilationReporter
from ..runtime.backend import CasadiDMArray, JaxArray, NumpyArray
from ..runtime.batch import BatchModel
from ..runtime.functions import CasadiFunctionSet, DefaultPFn, RuntimeFunctions
from ..runtime.model import (
    CasadiModel,
    CompiledModel,
    ModelDescription,
    ModelInspection,
    NativeModel,
    NumericalSettings,
    TargetKind,
    TargetProvenance,
)
from ..targets import (
    CppTarget,
    NativeBatchTarget,
    NativeTarget,
    Px4Target,
    PythonTarget,
    _BuiltinTarget,
    casadi,
    jax,
    numpy,
)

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
    integrator: str = "euler"
    so3_integrator: SO3Integrator = "rkmk"
    dt: float = 0.01
    artifact_dir: Path = field(default_factory=lambda: Path("build/flyruler"))
    cache_policy: ArtifactCachePolicy = "reuse"
    verbosity: CompilationVerbosity = "quiet"
    color: bool = True

    def __post_init__(self) -> None:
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
    def __init__(self, spec: CompilerSpec | None = None):
        self.spec = spec or CompilerSpec()

    @overload
    def compile(
        self, source: PyIrBuilder, *, target: _BuiltinTarget[Literal["numpy"]] = numpy
    ) -> CompiledModel[NumpyArray]: ...

    @overload
    def compile(
        self, source: PyIrBuilder, *, target: _BuiltinTarget[Literal["jax"]]
    ) -> CompiledModel[JaxArray]: ...

    @overload
    def compile(
        self, source: PyIrBuilder, *, target: _BuiltinTarget[Literal["casadi"]]
    ) -> CasadiModel: ...

    @overload
    def compile(
        self, source: PyIrBuilder, *, target: PythonTarget[ArrayT]
    ) -> CompiledModel[ArrayT]: ...

    @overload
    def compile(self, source: PyIrBuilder, *, target: NativeTarget) -> NativeModel: ...

    @overload
    def compile(
        self, source: PyIrBuilder, *, target: NativeBatchTarget
    ) -> BatchModel: ...

    def compile(self, source: PyIrBuilder, *, target: object = numpy) -> object:
        if isinstance(target, NativeTarget):
            return self._compile_native(source, target, batch_size=None)
        if isinstance(target, NativeBatchTarget):
            return self._compile_native(source, target, batch_size=target.batch_size)
        if isinstance(target, PythonTarget):
            return self._compile_custom(source, target.backend)
        if target is numpy:
            return self._compile_numpy(source)
        if target is jax:
            return self._compile_jax(source)
        if target is casadi:
            return self._compile_casadi(source)
        raise TypeError(f"Unsupported compiler target: {target!r}")

    def _compile_numpy(self, source: PyIrBuilder) -> CompiledModel[NumpyArray]:
        return self._compile_backend_model(source, numpy_backend)

    def _compile_jax(self, source: PyIrBuilder) -> CompiledModel[JaxArray]:
        return self._compile_backend_model(source, jax_backend)

    def _compile_custom[ArrayT](
        self, source: PyIrBuilder, backend: Backend[ArrayT]
    ) -> CompiledModel[ArrayT]:
        return self._compile_backend_model(source, backend)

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
        reporter = _CompilationReporter(
            "compile", source.name, backend.name, spec.verbosity, spec.color
        )
        store = _ArtifactStore(spec.artifact_dir)
        artifact_spec = ProgramArtifactSpec(
            backend.name, spec.dt, spec.integrator, spec.so3_integrator
        )
        artifact: Artifact | None = None
        plan: PyCompiledPlan
        program: BackendProgram[ArrayT]
        location = None
        if spec.cache_policy != "off":
            location = store.locate_program(source, artifact_spec)
            manifest_path = location.program_dir / "manifest.json"
            if spec.cache_policy in ("reuse", "readonly") and manifest_path.is_file():
                artifact = store.open(manifest_path, expected_kind="program")
                plan = PyCompiledPlan.from_artifact_bytes(
                    artifact.file(ArtifactFile.COMPILED_PLAN).read_bytes()
                )
                if ArtifactFile.ASSETS in artifact.files:
                    PAYLOADS.load(artifact.file(ArtifactFile.ASSETS))
                description = ModelDescription.from_plan(plan, name=source.name)
                source_code = artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
                    encoding="utf-8"
                )
                if backend is casadi_backend:
                    from ..codegen.casadi.functions import restore_casadi_function_set

                    function_files = {
                        role: artifact.file(role)
                        for role in (
                            ArtifactFile.CONTINUOUS_FUNCTION,
                            ArtifactFile.CONSTRAIN_FUNCTION,
                            ArtifactFile.DISCRETE_FUNCTION,
                        )
                    }
                    restored_program = backend.create_codegen().restore(
                        plan,
                        description,
                        source_code,
                        dt=spec.dt,
                        build_casadi_functions=False,
                    )
                    functions = restore_casadi_function_set(
                        function_files,
                        cast(
                            DefaultPFn[CasadiDMArray] | None,
                            restored_program.runtime_functions.default_p_fn,
                        ),
                    )
                    program = BackendProgram(
                        source_code=source_code,
                        runtime_functions=cast(
                            RuntimeFunctions[ArrayT], functions.numeric
                        ),
                        casadi_functions=functions,
                    )
                else:
                    program = backend.create_codegen().restore(
                        plan, description, source_code, dt=spec.dt
                    )
                reporter.event(
                    "program", "cache_hit", message=str(artifact.path), level="summary"
                )
            else:
                reporter.event(
                    "program", "cache_miss", message=str(manifest_path), level="summary"
                )
                if spec.cache_policy == "readonly":
                    raise FileNotFoundError(
                        f"FlyRuler readonly program cache miss: {manifest_path}"
                    )
                lock_path = (
                    location.program_dir.parent / f".{location.program_key}.lock"
                )
                with store.lock(lock_path):
                    cached = spec.cache_policy == "reuse" and manifest_path.is_file()
                    if cached:
                        artifact = store.open(manifest_path, expected_kind="program")
                        plan = PyCompiledPlan.from_artifact_bytes(
                            artifact.file(ArtifactFile.COMPILED_PLAN).read_bytes()
                        )
                        if ArtifactFile.ASSETS in artifact.files:
                            PAYLOADS.load(artifact.file(ArtifactFile.ASSETS))
                        description = ModelDescription.from_plan(plan, name=source.name)
                        source_code = artifact.file(
                            ArtifactFile.BACKEND_SOURCE
                        ).read_text(encoding="utf-8")
                        if backend is casadi_backend:
                            from ..codegen.casadi.functions import (
                                restore_casadi_function_set,
                            )

                            function_files = {
                                role: artifact.file(role)
                                for role in (
                                    ArtifactFile.CONTINUOUS_FUNCTION,
                                    ArtifactFile.CONSTRAIN_FUNCTION,
                                    ArtifactFile.DISCRETE_FUNCTION,
                                )
                            }
                            restored_program = backend.create_codegen().restore(
                                plan,
                                description,
                                source_code,
                                dt=spec.dt,
                                build_casadi_functions=False,
                            )
                            functions = restore_casadi_function_set(
                                function_files,
                                cast(
                                    DefaultPFn[CasadiDMArray] | None,
                                    restored_program.runtime_functions.default_p_fn,
                                ),
                            )
                            program = BackendProgram(
                                source_code=source_code,
                                runtime_functions=cast(
                                    RuntimeFunctions[ArrayT], functions.numeric
                                ),
                                casadi_functions=functions,
                            )
                        else:
                            program = backend.create_codegen().restore(
                                plan, description, source_code, dt=spec.dt
                            )
                        reporter.event(
                            "program",
                            "cache_hit",
                            message=str(artifact.path),
                            level="summary",
                        )
                    else:
                        cached_plan = (
                            store.load_plan(location)
                            if spec.cache_policy == "reuse"
                            else None
                        )
                        reporter.event(
                            "plan",
                            "cache_hit" if cached_plan is not None else "cache_miss",
                        )
                        if cached_plan is None:
                            started = perf_counter()
                            plan = PyCompiler.compile_from_builder(source)
                            reporter.event(
                                "rust",
                                "completed",
                                elapsed_seconds=perf_counter() - started,
                            )
                        else:
                            plan = cached_plan
                        if plan.has_errors:
                            raise ValueError(self._format_compiler_diagnostics(plan))
                        description = ModelDescription.from_plan(plan, name=source.name)
                        started = perf_counter()
                        program = backend.create_codegen().compile(
                            plan,
                            description,
                            dt=spec.dt,
                            integrator=spec.integrator,
                            so3_integrator=spec.so3_integrator,
                        )
                        reporter.event(
                            "program",
                            "completed",
                            elapsed_seconds=perf_counter() - started,
                        )
                        extra_files = None
                        if backend is casadi_backend:
                            from ..codegen.casadi.functions import (
                                persist_casadi_function_set,
                            )

                            if program.casadi_functions is None:
                                raise RuntimeError(
                                    "CasADi code generation returned no canonical "
                                    "functions"
                                )
                            extra_files = persist_casadi_function_set(
                                program.casadi_functions, location.program_dir
                            )
                        artifact = store.publish_program(
                            source=source,
                            plan=plan,
                            plan_bytes=bytes(plan.to_artifact_bytes()),
                            source_code=program.source_code,
                            location=location,
                            spec=artifact_spec,
                            extra_files=extra_files,
                        )
                        reporter.event(
                            "artifact", "completed", message=str(artifact.path)
                        )
        else:
            started = perf_counter()
            plan = PyCompiler.compile_from_builder(source)
            reporter.event(
                "rust", "completed", elapsed_seconds=perf_counter() - started
            )
            if plan.has_errors:
                raise ValueError(self._format_compiler_diagnostics(plan))
            description = ModelDescription.from_plan(plan, name=source.name)
            started = perf_counter()
            program = backend.create_codegen().compile(
                plan,
                description,
                dt=spec.dt,
                integrator=spec.integrator,
                so3_integrator=spec.so3_integrator,
            )
            reporter.event(
                "program", "completed", elapsed_seconds=perf_counter() - started
            )
        description = ModelDescription.from_plan(plan, name=source.name)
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
        inspection = ModelInspection(
            raw_plan=plan,
            system_ir=store.system_schema(source, include_exprs=True),
            sources={backend.name: program.source_code},
            assets=PAYLOADS.collect((plan.param_defaults, plan.resources)),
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
            settings=NumericalSettings(spec.dt, spec.integrator, spec.so3_integrator),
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
    ) -> NativeModel | BatchModel:
        build = self._compile_program(source, casadi_backend)
        if build.program.casadi_functions is None:
            raise RuntimeError("Native compilation requires canonical CasADi functions")
        native = self._build_native_program(
            function_set=build.program.casadi_functions,
            description=build.description,
            settings=build.settings,
            upstream=build.artifact,
            target=target,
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
    ) -> BatchModel: ...

    def convert(
        self, model: CasadiModel, *, target: NativeTarget | NativeBatchTarget
    ) -> NativeModel | BatchModel:
        return self._convert_native(model, target)

    def _convert_native(
        self, model: CasadiModel, target: NativeTarget | NativeBatchTarget
    ) -> NativeModel | BatchModel:
        batch_size = None if isinstance(target, NativeTarget) else target.batch_size
        native = self._build_native_program(
            function_set=model.function_set,
            description=model.description,
            settings=model.settings,
            upstream=model.artifact,
            target=target,
        )
        inspection = replace(model.inspect, runtime_files=native.runtime_files)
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
        description: ModelDescription,
        settings: NumericalSettings,
        upstream: Artifact | None,
        target: NativeTarget | NativeBatchTarget,
    ) -> _NativeBuild:
        import pybind11

        from ..codegen.casadi.builder import build_native_module, native_toolchain_info
        from ..codegen.casadi.functions import casadi_function_serializations
        from ..codegen.casadi.native import (
            generate_native_code,
            native_module_name,
            native_target_batch_size,
            native_target_name,
            native_target_num_threads,
        )
        from ..runtime.native import load_native_functions

        spec = self.spec
        mode = native_target_name(target)
        batch_size = native_target_batch_size(target)
        num_threads = native_target_num_threads(target)
        build_type = target.build_type
        reporter = _CompilationReporter(
            "compile", description.name, mode, spec.verbosity, spec.color
        )
        store = _ArtifactStore(spec.artifact_dir)
        template_root = Path(__file__).resolve().parent / "codegen" / "casadi"
        template_paths = tuple(sorted(template_root.rglob("*.py"))) + tuple(
            sorted(template_root.rglob("*.jinja2"))
        )
        upstream_key = (
            upstream.key
            if upstream is not None
            else store.content_key(casadi_function_serializations(function_set))
        )
        native_key = store.content_key(
            {
                "program": upstream_key,
                "target": mode,
                "batch_size": batch_size,
                "num_threads": num_threads,
                "build_type": build_type,
                "dt": settings.dt,
                "integrator": settings.integrator,
                "so3_integrator": settings.so3_integrator,
                "python_abi": sys.implementation.cache_tag,
                "platform": platform.system(),
                "machine": platform.machine(),
                "casadi": importlib.metadata.version("casadi"),
                "pybind11": pybind11.__version__,
                "toolchain": native_toolchain_info(),
            },
            template_paths,
        )
        module_name = native_module_name(native_key, mode)
        dependencies: dict[str, Artifact] = (
            {upstream.kind: upstream} if upstream is not None else {}
        )

        def load(
            module_path: Path,
            artifact: Artifact | None,
            owner: TemporaryDirectory[str] | None,
        ) -> _NativeBuild:
            functions = load_native_functions(
                module_path,
                description,
                batch_size=(None if isinstance(target, NativeTarget) else batch_size),
                default_p_fn=function_set.numeric.default_p_fn,
            )
            runtime_files = (
                {ArtifactFile.NATIVE_MODULE: module_path}
                if artifact is None
                else dict(artifact.files)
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
            )
            module_path = build_native_module(
                source_dir, build_dir, target, reporter=reporter
            )
            return load(module_path, None, temporary)

        if upstream is not None and upstream.kind == "program":
            system_dir = upstream.dependency("system").path.parent
        else:
            system_dir = spec.artifact_dir / description.name / "system"
        target_dir = system_dir / "targets" / mode
        native_dir = target_dir / native_key
        manifest_path = native_dir / "manifest.json"
        if spec.cache_policy in ("reuse", "readonly") and manifest_path.is_file():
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
        target_dir.mkdir(parents=True, exist_ok=True)
        with store.lock(target_dir / f".{native_key}.lock"):
            if spec.cache_policy == "reuse" and manifest_path.is_file():
                artifact = store.open(manifest_path, expected_kind="native")
                return load(artifact.file(ArtifactFile.NATIVE_MODULE), artifact, None)
            if native_dir.exists():
                shutil.rmtree(native_dir)
            source_dir = native_dir / "src"
            build_dir = native_dir / "build"
            generate_native_code(
                function_set,
                description,
                settings,
                target,
                source_dir,
                module_name,
                reporter,
            )
            built_module = build_native_module(
                source_dir,
                build_dir,
                target,
                configure_log=native_dir / "configure.log",
                build_log=native_dir / "build.log",
                reporter=reporter,
            )
            stored_module = native_dir / built_module.name
            shutil.copy2(built_module, stored_module)
            files = {
                ArtifactFile.NATIVE_MODULE: stored_module,
                ArtifactFile.GENERATED_C_SOURCE: source_dir / "combined.c",
                ArtifactFile.GENERATED_C_HEADER: source_dir / "combined.h",
                ArtifactFile.WRAPPER_SOURCE: source_dir / "wrapper.cpp",
                ArtifactFile.CMAKE_PROJECT: source_dir / "CMakeLists.txt",
                ArtifactFile.MODEL_INFO: source_dir / "model_info.json",
                ArtifactFile.CONFIGURE_LOG: native_dir / "configure.log",
                ArtifactFile.BUILD_LOG: native_dir / "build.log",
            }
            artifact = store.publish(
                native_dir,
                kind="native",
                key=native_key,
                metadata={
                    "module_name": module_name,
                    "backend": "numpy",
                    "target": mode,
                    "batch_size": (
                        batch_size if isinstance(target, NativeBatchTarget) else None
                    ),
                    "dt": settings.dt,
                    "integrator": settings.integrator,
                    "so3_integrator": settings.so3_integrator,
                    "platform": platform.system(),
                    "machine": platform.machine(),
                    "python_abi": sysconfig.get_config_var("SOABI"),
                    "config": {
                        "target": mode,
                        "batch_size": batch_size,
                        "num_threads": num_threads,
                        "build_type": build_type,
                        "dt": settings.dt,
                        "integrator": settings.integrator,
                        "so3_integrator": settings.so3_integrator,
                    },
                    "toolchain": {
                        "casadi": importlib.metadata.version("casadi"),
                        "pybind11": pybind11.__version__,
                        "python_abi": sysconfig.get_config_var("SOABI"),
                        "platform": platform.system(),
                        "machine": platform.machine(),
                        **native_toolchain_info(),
                    },
                },
                dependencies=dependencies,
                files=files,
            )
        return load(stored_module, artifact, None)

    def export(
        self,
        source: PyIrBuilder | CasadiModel,
        *,
        target: CppTarget | Px4Target,
        output_dir: Path,
        overwrite: bool = False,
    ) -> CodegenProject:
        from ..codegen.casadi.project import codegen_project

        if isinstance(source, PyIrBuilder):
            build = self._compile_program(source, casadi_backend)
            function_set = build.program.casadi_functions
            if function_set is None:
                raise RuntimeError("CasADi export requires canonical CasADi functions")
            description = build.description
            settings = build.settings
            upstream = build.artifact
        else:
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
            overwrite=overwrite,
            artifact_dir=self.spec.artifact_dir,
            cache_policy=self.spec.cache_policy,
            verbosity=self.spec.verbosity,
            color=self.spec.color,
        )

    def save(
        self,
        model: CompiledModel[ArrayT] | BatchModel,
        *,
        output_dir: str | Path,
        overwrite: bool = False,
    ) -> Artifact:
        from ..artifacts.io import save_model

        return save_model(model, output_dir, overwrite=overwrite)

    @staticmethod
    def inspect(path: str | Path) -> ArtifactInfo:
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
    def load(path: str | Path, *, target: NativeTarget) -> NativeModel: ...
    @staticmethod
    @overload
    def load(path: str | Path, *, target: NativeBatchTarget) -> BatchModel: ...
    @staticmethod
    def load(
        path: str | Path,
        *,
        target: _BuiltinTarget[Literal["numpy"]]
        | _BuiltinTarget[Literal["jax"]]
        | _BuiltinTarget[Literal["casadi"]]
        | PythonTarget[ArrayT]
        | NativeTarget
        | NativeBatchTarget,
    ) -> (
        CompiledModel[NumpyArray]
        | CompiledModel[JaxArray]
        | CasadiModel
        | NativeModel
        | BatchModel
        | CompiledModel[ArrayT]
    ):
        from .model_loading import load_model

        return load_model(path, target=target)
