"""Generate, cache, build, restore, and load a native Python module.

This is the complete native target implementation. ``api.py`` only dispatches
to it, ``builder.py`` owns the CMake process boundary, and ``ArtifactStore``
owns manifests, checksums, and file locking. Keeping this lifecycle together
makes the cold and warm paths visible without a target-class hierarchy.

The generated wrapper exposes a flat C-compatible ABI. FlyRuler's public
vectors are row-major, while CasADi stores matrices column-major internally.
That conversion has already happened in the compiled CasADi functions, so the
wrapper must forward the flat buffers without reinterpreting model shapes.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import platform
import shutil
import subprocess
import sys
import tempfile
from importlib.metadata import version
from pathlib import Path
from time import perf_counter
from typing import Protocol, cast

import casadi as ca
import numpy as np
import pybind11
from jinja2 import Environment, FileSystemLoader, StrictUndefined
from numpy.typing import NDArray

import fly_ruler_core as fr
from fly_ruler_core import Artifact, ArtifactFile, CompiledModel, Compiler

from ...artifact_store import _ArtifactStore
from ...artifacts import ConstrainFn, DiscreteFn, GeneratedModule, StepFn
from ...progress import _CompilationReporter
from ...runtime.backend import CasadiArray
from .builder import build_native_module, native_toolchain_info
from .functions import load_or_create_casadi_functions
from .spec import NativeCodegenSpec

_NATIVE_TEMPLATE_DIR = Path(__file__).resolve().parent / "templates" / "native_python"
type NativeArray = NDArray[np.float64]


class _NativeModule(Protocol):
    """Typed view of the three functions exported by the pybind11 wrapper."""

    def continuous_fn(
        self, t: object, x: NativeArray, xd: NativeArray, u: NativeArray, p: NativeArray
    ) -> tuple[NativeArray, NativeArray, NativeArray, NativeArray]: ...

    def discrete_fn(
        self, t: object, x: NativeArray, xd: NativeArray, u: NativeArray, p: NativeArray
    ) -> tuple[NativeArray, NativeArray, NativeArray, NativeArray]: ...

    def constrain_fn(
        self, t: object, x: NativeArray, xd: NativeArray, u: NativeArray, p: NativeArray
    ) -> NativeArray: ...


def generate_native_code(
    model: CompiledModel[CasadiArray],
    spec: NativeCodegenSpec,
    output_dir: Path,
    module_name: str | None = None,
    reporter: _CompilationReporter | None = None,
) -> Path:
    """Materialize all sources required to build one native Python module.

    CasADi reports integer and floating-point workspace sizes for every
    generated function. The wrapper template owns those fixed-size workspaces,
    which avoids heap allocation on each model step and permits independent
    workspaces for batched worker threads.
    """
    reporter = reporter or _CompilationReporter(
        "codegen", "native", "native_python", spec.verbosity, spec.color
    )
    output_dir.mkdir(parents=True, exist_ok=True)

    started = perf_counter()
    continuous, constrain, discrete = load_or_create_casadi_functions(model)
    reporter.event(
        "casadi_fn",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={
            "continuous_nodes": int(continuous.n_nodes()),
            "discrete_nodes": int(discrete.n_nodes()),
        },
    )

    # A single translation unit lets the C compiler optimize shared CasADi
    # runtime helpers and keeps native artifacts easy to inspect.
    started = perf_counter()
    generator = ca.CodeGenerator(
        "combined.c",
        {
            "with_header": True,
            "with_mem": True,
            "main": False,
            # CasADi 3.8 rejects with_mem unless force_canonical is set as well.
            "force_canonical": True,
        },
    )
    generator.add(continuous)
    generator.add(constrain)
    generator.add(discrete)
    generator.generate(f"{output_dir}/")
    generated_c = output_dir / "combined.c"
    reporter.event(
        "casadi_c",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={"bytes": generated_c.stat().st_size},
    )

    if module_name is None:
        routing = model.plan.routing.dump() if model.plan.routing else ""
        identity = hashlib.sha256(str(routing).encode()).hexdigest()[:8]
        module_name = f"_fly_ruler_native_{identity}"

    started = perf_counter()
    dimensions = {
        "n_x": model.n_x,
        "n_xdot": model.n_xdot,
        "n_xd": model.n_xd,
        "n_u": model.n_u,
        "n_p": model.n_p,
        "n_y": model.n_y,
        "n_e": model.n_e,
        "batch_size": spec.batch_size,
        "num_threads": spec.num_threads,
        "build_type": spec.build_type,
    }
    (output_dir / "model_info.json").write_text(
        json.dumps(dimensions, indent=2), encoding="utf-8"
    )

    templates = Environment(
        loader=FileSystemLoader(_NATIVE_TEMPLATE_DIR),
        undefined=StrictUndefined,
        autoescape=False,
        keep_trailing_newline=True,
    )
    template_values = {
        "MODULE_NAME": module_name,
        "N_X": model.n_x,
        "N_XDOT": model.n_xdot,
        "N_XD": model.n_xd,
        "N_U": model.n_u,
        "N_P": model.n_p,
        "N_Y": model.n_y,
        "N_E": model.n_e,
        "BATCH_SIZE": spec.batch_size,
        "NUM_THREADS": spec.num_threads or 0,
        "DT": repr(float(model.dt)),
    }
    (output_dir / "wrapper.cpp").write_text(
        templates.get_template("wrapper.cpp.jinja2").render(**template_values),
        encoding="utf-8",
    )

    # pybind11 and CasADi are build-time header providers. Their resolved paths
    # are recorded directly in CMake so a restored source artifact does not
    # depend on implicit CMAKE_PREFIX_PATH state.
    (output_dir / "CMakeLists.txt").write_text(
        templates.get_template("CMakeLists.txt.jinja2").render(
            MODULE_NAME=module_name,
            BUILD_TYPE=spec.build_type,
            PYBIND11_CMAKE_DIR=str(Path(pybind11.get_cmake_dir())),
            ENABLE_OPENMP="ON" if spec.batch_size > 1 else "OFF",
            OUTPUT_DIR=str(output_dir),
            CASADI_INCLUDE=str(Path(ca.__file__).parent / "include"),
        ),
        encoding="utf-8",
    )
    reporter.event(
        "wrapper",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={"directory": str(output_dir)},
    )
    return output_dir


def _load_native_module(module_path: Path, module_name: str) -> _NativeModule:
    """Load one exact extension path without searching ``sys.path``."""
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise RuntimeError(f"Failed to load native module from {module_path}")
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[module_name] = module
    module_spec.loader.exec_module(module)
    return cast(_NativeModule, module)


def _wrap_native_model(
    source: CompiledModel[CasadiArray],
    native: _NativeModule,
    artifact: Artifact | None,
) -> CompiledModel[NativeArray]:
    """Give the extension the same explicit runtime surface as other backends.

    pybind11 accepts many buffer-like objects, but accepting arbitrary strides
    would make native behavior differ from generated NumPy code. This boundary
    therefore converts every input once to contiguous float64 storage. The
    returned model reuses the CasADi plan, so all path-based variable views and
    vector slices remain identical across the two compilation stages.
    """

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
        n_e=source.n_e,
    )
    return CompiledModel(module, source.plan, fr.backends.numpy, source.dt, artifact)


def _restore_native_artifact(path: Path) -> CompiledModel[NativeArray]:
    """Restore the extension and its parent CasADi model from one manifest."""
    artifact = _ArtifactStore(path.parent).open(path, expected_kind="native")
    source = Compiler.load_artifact(
        artifact.dependency("backend").manifest_path,
        backend=fr.backends.casadi,
    )
    module_name = artifact.metadata.get("module_name")
    if not isinstance(module_name, str):
        raise ValueError(f"Native artifact has no module_name metadata: {path}")
    native = _load_native_module(artifact.file(ArtifactFile.NATIVE_MODULE), module_name)
    return _wrap_native_model(source, native, artifact)


def codegen_native(
    model: CompiledModel[CasadiArray], spec: NativeCodegenSpec
) -> CompiledModel[NativeArray]:
    """Compile or restore a CasADi model as a pybind11 extension.

    Cache lookup deliberately happens before ``load_or_create_casadi_functions``
    and ``ca.CodeGenerator``. A warm native compile therefore loads only the
    backend manifest and shared library; large models such as GTM do not rebuild
    their symbolic graph or C source.
    """
    if model.artifact is None:
        model_name = "in_memory"
    else:
        system_artifact = model.artifact.dependency("system")
        declared_name = system_artifact.metadata.get("name")
        model_name = (
            declared_name
            if isinstance(declared_name, str)
            else system_artifact.key[:12]
        )
    reporter = _CompilationReporter(
        "codegen", model_name, "native_python", spec.verbosity, spec.color
    )

    # Phase 1: identify the complete native ABI. The key includes source and
    # template contents in addition to versions because an editable checkout
    # can change generated code without changing the package version.
    implementation = Path(__file__).resolve().parent
    identity_store = _ArtifactStore(Path("build/flyruler"))
    model_key = (
        model.artifact.key
        if model.artifact is not None
        else identity_store.content_key(model.module.source_code)
    )
    started = perf_counter()
    native_key = identity_store.content_key(
        {
            "model": model_key,
            "batch_size": spec.batch_size,
            "num_threads": spec.num_threads,
            "build_type": spec.build_type,
            "python_abi": sys.implementation.cache_tag,
            "platform": platform.system(),
            "machine": platform.machine(),
            "casadi": version("casadi"),
            "pybind11": pybind11.__version__,
            "toolchain": native_toolchain_info(),
        },
        tuple(sorted(implementation.rglob("*.py")))
        + tuple(sorted(implementation.rglob("*.jinja2"))),
    )
    reporter.event(
        "identity",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={"native_key": native_key[:12]},
        level="debug",
    )

    if spec.cache_policy == "off":
        reporter.event(
            "native", "cache_miss", message="cache disabled", level="summary"
        )
        # Phase 2a: off mode is intentionally ephemeral. It exercises the same
        # source generator and CMake builder, but publishes no manifest because
        # the temporary source/build tree disappears with this call.
        with tempfile.TemporaryDirectory(prefix="flyruler-native-") as directory:
            source_dir = Path(directory)
            module_name = f"_fly_ruler_native_{native_key[:16]}"
            generate_native_code(model, spec, source_dir, module_name, reporter)
            module_path = build_native_module(
                source_dir, source_dir / "build", spec, reporter=reporter
            )
            started = perf_counter()
            result = _wrap_native_model(
                model, _load_native_module(module_path, module_name), None
            )
            reporter.event(
                "module",
                "completed",
                elapsed_seconds=perf_counter() - started,
                details={"bytes": module_path.stat().st_size},
            )
            result.compilation_report = reporter.finish(
                details={"cache": "off", "module_bytes": module_path.stat().st_size}
            )
            return result

    if model.artifact is None:
        raise ValueError(
            "Persistent codegen requires a CasADi backend artifact; compile with "
            "CompilerSpec(cache_policy='reuse') or use "
            "NativeCodegenSpec(cache_policy='off')."
        )

    # Phase 2b: locate the persistent native artifact beside its system and
    # backend dependencies. Backend artifacts live at
    # <root>/<model>/<system>/backends/<backend>/<backend-key>. ArtifactStore
    # created this schema, while all paths inside an artifact still come from
    # its manifest rather than being guessed here.
    system_dir = model.artifact.dependency("system").path.parent
    store = _ArtifactStore(system_dir)
    native_dir = system_dir / "native" / native_key
    manifest_path = native_dir / "manifest.json"
    if spec.cache_policy in ("reuse", "readonly") and manifest_path.is_file():
        reporter.event("native", "cache_hit", message=str(native_dir), level="summary")
        started = perf_counter()
        result = _restore_native_artifact(manifest_path)
        reporter.event(
            "restore",
            "completed",
            elapsed_seconds=perf_counter() - started,
            details={
                "module_bytes": result.artifact.file(ArtifactFile.NATIVE_MODULE)
                .stat()
                .st_size
                if result.artifact
                else 0
            },
        )
        result.compilation_report = reporter.finish(details={"cache": "hit"})
        return result
    reporter.event("native", "cache_miss", message=str(native_dir), level="summary")
    if spec.cache_policy == "readonly":
        reporter.event(
            "native",
            "failed",
            message="readonly cache miss",
            level="summary",
        )
        raise FileNotFoundError(f"FlyRuler readonly native cache miss: {manifest_path}")

    reporter.event(
        "lock",
        "waiting",
        message=str(native_dir.parent / f".{native_key}.lock"),
        level="debug",
    )
    started = perf_counter()
    with store.lock(native_dir.parent / f".{native_key}.lock"):
        reporter.event(
            "lock",
            "completed",
            elapsed_seconds=perf_counter() - started,
        )
        if spec.cache_policy == "reuse" and manifest_path.is_file():
            reporter.event(
                "native",
                "cache_hit",
                message="published by another process",
                level="summary",
            )
            started = perf_counter()
            result = _restore_native_artifact(manifest_path)
            reporter.event(
                "restore", "completed", elapsed_seconds=perf_counter() - started
            )
            result.compilation_report = reporter.finish(details={"cache": "hit"})
            return result
        if native_dir.exists() and spec.cache_policy == "rebuild":
            shutil.rmtree(native_dir)

        # Phase 3: generate and build while holding the content-key lock. A
        # second process rechecks the manifest above before doing expensive
        # CasADi C generation.
        source_dir = native_dir / "src"
        build_dir = native_dir / "build"
        module_name = f"_fly_ruler_native_{native_key[:16]}"
        generate_native_code(model, spec, source_dir, module_name, reporter)
        try:
            built_module = build_native_module(
                source_dir,
                build_dir,
                spec,
                configure_log=native_dir / "configure.log",
                build_log=native_dir / "build.log",
                reporter=reporter,
            )
        except (subprocess.CalledProcessError, RuntimeError) as error:
            failed_dir = system_dir / "failed" / native_key
            failed_dir.parent.mkdir(parents=True, exist_ok=True)
            if failed_dir.exists():
                shutil.rmtree(failed_dir)
            native_dir.replace(failed_dir)
            reporter.event(
                "native",
                "failed",
                message=f"sources and logs retained at {failed_dir}",
                level="summary",
            )
            raise RuntimeError(
                f"Native build failed; sources and logs were retained at {failed_dir}."
            ) from error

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
        # Phase 4: publish the exact module, sources, logs, dependency, and
        # toolchain fingerprint as one restorable artifact.
        started = perf_counter()
        artifact = store.publish(
            native_dir,
            kind="native",
            key=native_key,
            metadata={
                "module_name": module_name,
                "toolchain": {
                    "casadi": version("casadi"),
                    "pybind11": pybind11.__version__,
                    "python_abi": sys.implementation.cache_tag,
                    "platform": platform.system(),
                    "machine": platform.machine(),
                    **native_toolchain_info(),
                },
                "config": {
                    "batch_size": spec.batch_size,
                    "num_threads": spec.num_threads,
                    "build_type": spec.build_type,
                },
            },
            dependencies={"backend": model.artifact},
            files=files,
        )
        reporter.event(
            "artifact",
            "completed",
            elapsed_seconds=perf_counter() - started,
            message=str(artifact.path),
            details={"files": len(artifact.files)},
        )

    started = perf_counter()
    result = _wrap_native_model(
        model, _load_native_module(stored_module, module_name), artifact
    )
    reporter.event(
        "module",
        "completed",
        elapsed_seconds=perf_counter() - started,
        details={"bytes": stored_module.stat().st_size},
    )
    result.compilation_report = reporter.finish(
        details={"cache": "miss", "module_bytes": stored_module.stat().st_size}
    )
    return result
