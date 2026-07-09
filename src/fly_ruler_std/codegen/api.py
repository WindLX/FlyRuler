"""
Top-level API for FlyRuler native code generation.

Example::

    from fly_ruler_core import Compiler, CompilerSpec
    from fly_ruler_std.codegen import codegen, CodegenConfig

    model = Compiler(CompilerSpec(
        integrator="rk4", dt=0.01, backend=fr.backends.casadi
    )).compile(builder)
    native = codegen(model, CodegenConfig(vectorize=True, batch_size=16))

    x_dot, xd_next, y, effects = native.continuous_fn(t, x, xd, u, p)
"""

from __future__ import annotations

import importlib.util
import sys
import tempfile
from pathlib import Path
from types import ModuleType
from typing import cast

import casadi as ca
import fly_ruler_core as fr
from fly_ruler_core import CompiledModel

from .builder import build_native_module
from .cache import compute_cache_key, get_cached_module, save_build_artifacts
from .config import CodegenConfig
from .generator import generate_codegen_project, generate_native_code
from .model import NativeCompiledModel, _NativeModule
from .project import CodegenProject, CodegenProjectTarget


def _load_native_module(module_path: Path, module_name: str) -> ModuleType:
    """Dynamically load a compiled native extension module."""
    spec = importlib.util.spec_from_file_location(module_name, module_path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Failed to load native module from {module_path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module


def _is_casadi_backend(model: CompiledModel) -> bool:
    """Check whether the model was compiled with CasADi codegen backend."""
    return model.backend is fr.backends.casadi or model.backend.name == "casadi"


def codegen(
    model: CompiledModel[ca.SX],
    config: CodegenConfig | None = None,
) -> NativeCompiledModel:
    """Generate a native C++ implementation of a CasADi-based CompiledModel.

    The returned :class:`NativeCompiledModel` wraps the input
    ``CompiledModel`` but overrides the three executable functions with
    a compiled C++ module generated via CasADi's C code generation and
    pybind11.

    When ``config.vectorize`` is ``True`` and ``config.batch_size > 1``,
    the native functions process multiple samples in parallel using OpenMP.

    Args:
        model: A ``CompiledModel`` produced with
            ``CompilerSpec(backend=fr.backends.casadi)``.
        config: Code generation and build options. ``None`` uses defaults.

    Returns:
        A :class:`NativeCompiledModel` with native function implementations.

    Raises:
        TypeError: If ``model`` was not compiled with CasADi codegen backend.
        RuntimeError: If cmake is not available on PATH.
    """
    if config is None:
        config = CodegenConfig()
    if config.target != "native_python":
        raise ValueError(
            "codegen() builds Python native modules only. "
            "Use export_codegen_project() for cpp_project or px4_module targets."
        )

    if not _is_casadi_backend(model):
        raise TypeError(
            "codegen only supports models compiled with "
            "CompilerSpec(backend=fr.backends.casadi)."
        )

    with tempfile.TemporaryDirectory(prefix="fly_ruler_codegen_") as tmpdir:
        tmp_path = Path(tmpdir)

        # 1. First pass: generate with dummy name to obtain C source for hashing
        dummy_name = "_fly_ruler_codegen_temp"
        generate_native_code(model, config, tmp_path, dummy_name)
        c_source_for_cache = (tmp_path / "combined.c").read_text(encoding="utf-8")
        cache_key = compute_cache_key(c_source_for_cache, config)
        module_name = f"_fly_ruler_native_{cache_key}"

        cached = get_cached_module(cache_key, config.cache_dir_path)
        if cached is not None:
            cached_path, cached_name = cached
            native_mod = _load_native_module(cached_path, cached_name)
            return NativeCompiledModel(
                model=model,
                native_module=cast(_NativeModule, native_mod),
                build_info={
                    "cached": True,
                    "cache_key": cache_key,
                    "path": str(cached_path),
                },
            )

        # Cache miss — clean temp dir and regenerate with deterministic name
        import shutil

        for child in tmp_path.iterdir():
            if child.is_file():
                child.unlink()
            elif child.is_dir():
                shutil.rmtree(child)
        generate_native_code(model, config, tmp_path, module_name)

        build_dir = tmp_path / "build"
        module_path = build_native_module(tmp_path, build_dir, config)

        cached_path = save_build_artifacts(
            cache_key, module_path, config.cache_dir_path, module_name
        )
        native_mod = _load_native_module(cached_path, module_name)

        build_info = {
            "cached": False,
            "cache_key": cache_key,
            "module_path": str(cached_path),
            "build_dir": str(build_dir),
        }

    return NativeCompiledModel(
        model=model,
        native_module=cast(_NativeModule, native_mod),
        build_info=build_info,
    )


def export_codegen_project(
    model: CompiledModel[ca.SX],
    config: CodegenConfig,
) -> CodegenProject:
    """Export generated C/C++ sources for non-Python codegen targets."""

    if config.target not in {"cpp_project", "px4_module"}:
        raise ValueError(
            "export_codegen_project() expects target='cpp_project' or "
            "target='px4_module'."
        )
    if config.output_dir is None:
        raise ValueError("CodegenConfig.output_dir is required for project export.")
    if not _is_casadi_backend(model):
        raise TypeError(
            "project export only supports models compiled with "
            "CompilerSpec(backend=fr.backends.casadi)."
        )

    result = generate_codegen_project(model, config, config.output_dir)
    return CodegenProject(
        output_dir=config.output_dir,
        target=cast(CodegenProjectTarget, config.target),
        sources=[Path(path) for path in cast(list[Path], result["sources"])],
        headers=[Path(path) for path in cast(list[Path], result["headers"])],
        metadata_path=Path(cast(Path, result["metadata_path"])),
        build_hint=str(result["build_hint"]),
    )
