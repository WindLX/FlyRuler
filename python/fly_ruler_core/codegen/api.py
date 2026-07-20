"""Public CasADi native and standalone project code-generation API."""

from __future__ import annotations

import importlib.util
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import ModuleType
from typing import Protocol, cast, overload

import casadi as ca
import numpy as np
import pybind11
from numpy.typing import NDArray

import fly_ruler_core as fr
from fly_ruler_core import Artifact, ArtifactFile, CompiledModel, Compiler
from fly_ruler_core.artifact_store import (
    ArtifactStore,
    artifact_file,
    content_key,
    read_artifact_manifest,
)
from fly_ruler_core.artifacts import ConstrainFn, DiscreteFn, GeneratedModule, StepFn
from fly_ruler_core.codegen.project import CodegenProject

from .native_builder import build_native_module, native_toolchain_info
from .native_codegen import (
    generate_codegen_project,
    generate_native_code,
    sanitize_codegen_identifier,
)
from .spec import (
    CodegenSpec,
    CppProjectCodegenSpec,
    NativeCodegenSpec,
    Px4ModuleCodegenSpec,
)

NativeArray = NDArray[np.float64]


class _NativeModule(Protocol):
    def continuous_fn(
        self, t: object, x: NativeArray, xd: NativeArray, u: NativeArray, p: NativeArray
    ) -> tuple[NativeArray, NativeArray, NativeArray, NativeArray]: ...
    def discrete_fn(
        self, t: object, x: NativeArray, xd: NativeArray, u: NativeArray, p: NativeArray
    ) -> tuple[NativeArray, NativeArray, NativeArray, NativeArray]: ...
    def constrain_fn(
        self, t: object, x: NativeArray, xd: NativeArray, u: NativeArray, p: NativeArray
    ) -> NativeArray: ...


def _native_model(
    source: CompiledModel[ca.SX],
    native: _NativeModule,
    artifact: Artifact | None,
) -> CompiledModel[NativeArray]:
    def array(value: object) -> NativeArray:
        return cast(
            NativeArray, np.ascontiguousarray(np.asarray(value, dtype=np.float64))
        )

    def continuous(
        t: object, x: NativeArray, xd: NativeArray, u: NativeArray, p: NativeArray
    ) -> tuple[NativeArray, NativeArray, NativeArray, NativeArray]:
        return native.continuous_fn(array(t), array(x), array(xd), array(u), array(p))

    def discrete(
        t: object, x: NativeArray, xd: NativeArray, u: NativeArray, p: NativeArray
    ) -> tuple[NativeArray, NativeArray, NativeArray, NativeArray]:
        return native.discrete_fn(array(t), array(x), array(xd), array(u), array(p))

    def constrain(
        t: object, x: NativeArray, xd: NativeArray, u: NativeArray, p: NativeArray
    ) -> NativeArray:
        return native.constrain_fn(array(t), array(x), array(xd), array(u), array(p))

    module: GeneratedModule[NativeArray] = GeneratedModule(
        source_code="",
        continuous_fn=cast(StepFn[NativeArray], continuous),
        discrete_fn=cast(DiscreteFn[NativeArray], discrete),
        constrain_fn=cast(ConstrainFn[NativeArray], constrain),
        n_x=source.n_x,
        n_xdot=source.n_xdot,
        n_xd=source.n_xd,
        n_p=source.n_p,
        n_u=source.n_u,
        n_y=source.n_y,
    )
    return CompiledModel(module, source.plan, fr.backends.numpy, source.dt, artifact)


def _load_native_module(module_path: Path, module_name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load native module from {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _artifact_root(model: CompiledModel[ca.SX]) -> Path:
    if model.artifact is not None:
        system_dir = model.artifact.path.parents[2]
        return system_dir.parent.parent
    raise ValueError(
        "Persistent codegen requires a CasADi backend artifact; compile with "
        "CompilerSpec(cache_policy='reuse') or use "
        "NativeCodegenSpec(cache_policy='off')."
    )


def _model_key(model: CompiledModel[ca.SX]) -> str:
    if model.artifact is not None:
        return model.artifact.key
    return content_key(model.module.source_code)


def _native_from_manifest(path: Path) -> CompiledModel[NativeArray]:
    manifest_path, manifest = read_artifact_manifest(path, expected_kind="native")
    base = manifest_path.parent
    dependencies = cast(dict[str, str], manifest["dependencies"])
    core_manifest = (base / dependencies["backend"]).resolve()
    model = cast(CompiledModel[ca.SX], Compiler.load_artifact(core_manifest))
    module_path = artifact_file(manifest_path, manifest, ArtifactFile.NATIVE_MODULE)
    module_name = cast(str, manifest["module_name"])
    native_module = _load_native_module(module_path, module_name)
    files = {
        role: artifact_file(manifest_path, manifest, role)
        for role in (
            ArtifactFile.NATIVE_MODULE,
            ArtifactFile.GENERATED_C_SOURCE,
            ArtifactFile.GENERATED_C_HEADER,
            ArtifactFile.WRAPPER_SOURCE,
            ArtifactFile.CMAKE_PROJECT,
            ArtifactFile.MODEL_INFO,
            ArtifactFile.CONFIGURE_LOG,
            ArtifactFile.BUILD_LOG,
        )
    }
    artifact = Artifact(
        "native",
        str(manifest["native_key"]),
        base,
        model.artifact.system_path if model.artifact is not None else base.parents[1],
        manifest_path,
        True,
        files,
    )
    return _native_model(model, cast(_NativeModule, native_module), artifact)


def _codegen_native(
    model: CompiledModel[ca.SX], config: NativeCodegenSpec
) -> CompiledModel[NativeArray]:
    """Compile a CasADi model into a persistent pybind11 native module."""
    if model.backend is not fr.backends.casadi and model.backend.name != "casadi":
        raise TypeError("codegen() requires a CasADi CompiledModel.")
    if config.cache_policy not in ("reuse", "rebuild", "readonly", "off"):
        raise ValueError(f"Unsupported cache policy: {config.cache_policy!r}")
    if config.batch_size < 1:
        raise ValueError("NativeCodegenSpec.batch_size must be at least 1.")
    if config.num_threads is not None and config.num_threads < 1:
        raise ValueError("NativeCodegenSpec.num_threads must be at least 1.")

    implementation = Path(__file__).resolve().parent
    native_key = content_key(
        {
            "model": _model_key(model),
            "batch_size": config.batch_size,
            "num_threads": config.num_threads,
            "build_type": config.build_type,
            "python_abi": sys.implementation.cache_tag,
            "platform": platform.system(),
            "machine": platform.machine(),
            "casadi": ca.__version__,
            "pybind11": pybind11.__version__,
            "toolchain": native_toolchain_info(),
        },
        tuple(sorted(implementation.glob("*.py")))
        + tuple(sorted((implementation / "templates").rglob("*.jinja2"))),
    )
    if config.cache_policy == "off":
        with tempfile.TemporaryDirectory(prefix="flyruler-native-") as directory:
            source_dir = Path(directory)
            module_name = f"_fly_ruler_native_{native_key[:16]}"
            generate_native_code(model, config, source_dir, module_name)
            module_path = build_native_module(source_dir, source_dir / "build", config)
            loaded = _load_native_module(module_path, module_name)
            return _native_model(model, cast(_NativeModule, loaded), None)

    root = _artifact_root(model)
    store = ArtifactStore(root)
    if model.artifact is None:
        raise RuntimeError("CasADi artifact disappeared during native codegen.")
    system_dir = model.artifact.system_path
    core_manifest = model.artifact.manifest_path.resolve()
    native_dir = system_dir / "native" / native_key
    manifest_path = native_dir / "manifest.json"
    if config.cache_policy in ("reuse", "readonly") and manifest_path.is_file():
        return _native_from_manifest(manifest_path)
    if config.cache_policy == "readonly":
        raise FileNotFoundError(f"FlyRuler readonly native cache miss: {manifest_path}")
    lock = store.lock_path(native_dir.parent / f".{native_key}.lock")
    with lock:
        if config.cache_policy == "reuse" and manifest_path.is_file():
            return _native_from_manifest(manifest_path)
        if native_dir.exists() and config.cache_policy == "rebuild":
            shutil.rmtree(native_dir)
        source_dir = native_dir / "src"
        build_dir = native_dir / "build"
        module_name = f"_fly_ruler_native_{native_key[:16]}"
        generate_native_code(model, config, source_dir, module_name)
        try:
            module_path = build_native_module(
                source_dir,
                build_dir,
                config,
                configure_log=native_dir / "configure.log",
                build_log=native_dir / "build.log",
            )
        except (subprocess.CalledProcessError, RuntimeError) as error:
            failed_dir = system_dir / "failed" / native_key
            failed_dir.parent.mkdir(parents=True, exist_ok=True)
            if failed_dir.exists():
                shutil.rmtree(failed_dir)
            native_dir.replace(failed_dir)
            raise RuntimeError(
                f"Native build failed; sources and logs were retained at {failed_dir}."
            ) from error
        native_dir.mkdir(parents=True, exist_ok=True)
        stored_module = native_dir / module_path.name
        shutil.copy2(module_path, stored_module)
        native_files = {
            ArtifactFile.NATIVE_MODULE: stored_module,
            ArtifactFile.GENERATED_C_SOURCE: source_dir / "combined.c",
            ArtifactFile.GENERATED_C_HEADER: source_dir / "combined.h",
            ArtifactFile.WRAPPER_SOURCE: source_dir / "wrapper.cpp",
            ArtifactFile.CMAKE_PROJECT: source_dir / "CMakeLists.txt",
            ArtifactFile.MODEL_INFO: source_dir / "model_info.json",
            ArtifactFile.CONFIGURE_LOG: native_dir / "configure.log",
            ArtifactFile.BUILD_LOG: native_dir / "build.log",
        }
        manifest = {
            "schema_version": 1,
            "kind": "native",
            "native_key": native_key,
            "module_name": module_name,
            "dependencies": {"backend": os.path.relpath(core_manifest, native_dir)},
            "files": {
                role.value: {
                    "path": path.relative_to(native_dir).as_posix(),
                    "size": path.stat().st_size,
                    "checksum": store.checksum(path),
                }
                for role, path in native_files.items()
            },
            "toolchain": {
                "casadi": ca.__version__,
                "pybind11": pybind11.__version__,
                "python_abi": sys.implementation.cache_tag,
                "platform": platform.system(),
                "machine": platform.machine(),
                **native_toolchain_info(),
            },
            "config": {
                "batch_size": config.batch_size,
                "num_threads": config.num_threads,
                "build_type": config.build_type,
            },
        }
        store.write_manifest(manifest_path, manifest)
    loaded = _load_native_module(stored_module, module_name)
    artifact = Artifact(
        "native",
        native_key,
        native_dir,
        system_dir,
        manifest_path,
        False,
        native_files,
    )
    return _native_model(model, cast(_NativeModule, loaded), artifact)


def _codegen_project(
    model: CompiledModel[ca.SX],
    config: CppProjectCodegenSpec | Px4ModuleCodegenSpec,
) -> CodegenProject:
    """Export generated C/C++ sources for a standalone target."""
    if model.backend is not fr.backends.casadi and model.backend.name != "casadi":
        raise TypeError("Project export requires a CasADi CompiledModel.")
    if model.artifact is None:
        raise ValueError("Project codegen requires a persistent CasADi artifact.")
    templates = Path(__file__).resolve().parent / "templates"
    project_key = content_key(
        {
            "backend": model.artifact.key,
            "target": config.target,
            "project_name": config.project_name,
            "module_name": (
                config.module_name
                if config.target == "px4_module"
                else config.project_name
            ),
        },
        tuple(sorted(templates.rglob("*.jinja2"))),
    )
    project_dir = model.artifact.system_path / "projects" / config.target / project_key
    cached_project = project_dir / "project"
    manifest_path = project_dir / "manifest.json"
    cache_hit = manifest_path.is_file()
    if not manifest_path.is_file():
        project_dir.parent.mkdir(parents=True, exist_ok=True)
        store = ArtifactStore(model.artifact.system_path)
        with store.lock_path(project_dir.parent / f".{project_key}.lock"):
            if not manifest_path.is_file():
                result = generate_codegen_project(model, config, cached_project)
                generated_files = tuple(
                    path for path in sorted(cached_project.rglob("*")) if path.is_file()
                )
                store.write_manifest(
                    manifest_path,
                    {
                        "schema_version": 1,
                        "kind": "project",
                        "project_key": project_key,
                        "target": config.target,
                        "dependencies": {
                            "backend": os.path.relpath(
                                model.artifact.manifest_path, project_dir
                            )
                        },
                        "files": {
                            f"project/{path.relative_to(cached_project).as_posix()}": {
                                "path": path.relative_to(project_dir).as_posix(),
                                "size": path.stat().st_size,
                                "checksum": store.checksum(path),
                            }
                            for path in generated_files
                        },
                        "build_hint": result["build_hint"],
                    },
                )
    read_artifact_manifest(manifest_path, expected_kind="project")
    if config.output_dir.exists():
        shutil.rmtree(config.output_dir)
    shutil.copytree(cached_project, config.output_dir)
    if config.target == "cpp_project":
        artifact_files = {
            ArtifactFile.GENERATED_C_SOURCE: cached_project / "src" / "combined.c",
            ArtifactFile.GENERATED_C_HEADER: cached_project / "src" / "combined.h",
            ArtifactFile.WRAPPER_SOURCE: cached_project / "src" / "flyruler_model.cpp",
            ArtifactFile.CMAKE_PROJECT: cached_project / "CMakeLists.txt",
            ArtifactFile.MODEL_INFO: cached_project / "model_info.json",
            ArtifactFile.README: cached_project / "README.md",
        }
    else:
        module_name = sanitize_codegen_identifier(config.module_name)
        module_dir = cached_project / "src" / "modules" / module_name
        artifact_files = {
            ArtifactFile.GENERATED_C_SOURCE: module_dir / "combined.c",
            ArtifactFile.GENERATED_C_HEADER: module_dir / "combined.h",
            ArtifactFile.WRAPPER_SOURCE: module_dir / f"{module_name}.cpp",
            ArtifactFile.CMAKE_PROJECT: cached_project / "CMakeLists.txt",
            ArtifactFile.MODEL_INFO: module_dir / "model_info.json",
            ArtifactFile.README: cached_project / "README.md",
        }
    artifact = Artifact(
        "project",
        project_key,
        project_dir,
        model.artifact.system_path,
        manifest_path,
        cache_hit,
        artifact_files,
    )
    return CodegenProject(
        output_dir=config.output_dir,
        target=config.target,
        artifact=artifact,
        build_hint=(
            "cmake -S . -B build && cmake --build build"
            if config.target == "cpp_project"
            else f"make px4_sitl EXTERNAL_MODULES_LOCATION={config.output_dir}"
        ),
    )


@overload
def codegen(
    model: CompiledModel[ca.SX], spec: NativeCodegenSpec
) -> CompiledModel[NativeArray]: ...


@overload
def codegen(
    model: CompiledModel[ca.SX],
    spec: CppProjectCodegenSpec | Px4ModuleCodegenSpec,
) -> CodegenProject: ...


def codegen(
    model: CompiledModel[ca.SX], spec: CodegenSpec
) -> CompiledModel[NativeArray] | CodegenProject:
    """Generate one CasADi-derived runtime or source project."""
    match spec.target:
        case "native_python":
            return _codegen_native(model, spec)
        case "cpp_project" | "px4_module":
            return _codegen_project(model, spec)
