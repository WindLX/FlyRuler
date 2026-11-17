"""编译阶段的语义身份、目标要求与实现指纹，不执行生成。"""

from __future__ import annotations

import hashlib
import importlib.metadata
import platform
import sysconfig
from pathlib import Path
from typing import TYPE_CHECKING, cast

from fly_ruler_core import _core
from fly_ruler_core.artifacts.manifest import _SCHEMA_VERSION
from fly_ruler_core.artifacts.store import _ArtifactStore
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.model.declaration import ModelDeclaration
from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.operators._requirements import _CallRequirement, _requirements

if TYPE_CHECKING:
    from ._cmake import _NativeConfiguration

_PLAN_SCHEMA_VERSION = 9


def _plan_identity(
    store: _ArtifactStore, source: ModelDeclaration
) -> tuple[str, dict[str, object]]:
    """规范声明并计算 Rust 计划语义身份；不使用无序 CBOR 的字节顺序。"""

    canonical_ir = cast(
        dict[str, object],
        source.ir._artifact_schema(include_exprs=True, canonical=True),
    )
    system_key = store.content_key(
        {"schema": _SCHEMA_VERSION, "system_ir": canonical_ir}
    )
    compiler_digest = hashlib.sha256(Path(_core.__file__).read_bytes())
    compiler_digest.update(f"plan-schema:{_PLAN_SCHEMA_VERSION}".encode())
    key = store.content_key(
        {
            "schema": _PLAN_SCHEMA_VERSION,
            "system": system_key,
            "compiler": compiler_digest.hexdigest(),
        }
    )
    return key, canonical_ir


def _target_inputs(
    program: ModelProgram,
    target: object,
    options: CompileOptions,
    configuration: _NativeConfiguration | None,
) -> tuple[dict[str, object], tuple[_CallRequirement, ...], tuple[Path, ...]]:
    """解析本次生成身份，不装载数值执行适配器。"""

    from fly_ruler_core import targets

    metadata: dict[str, object]
    if isinstance(target, targets.NativeTarget | targets.NativeBatchTarget):
        batch = (
            target.batch_size if isinstance(target, targets.NativeBatchTarget) else None
        )
        assert configuration is not None
        metadata = {
            "backend": "numpy",
            "backend_options": {},
            "target": "native_batch" if batch is not None else "native",
            "target_config": {
                "batch_size": batch,
                "num_threads": target.num_threads
                if isinstance(target, targets.NativeBatchTarget)
                else None,
                "build_type": target.build_type,
                "resource_mode": target.resource_mode,
                "denormal_mode": target.denormal_mode,
            },
            "batch_size": batch,
            "denormal_mode": target.denormal_mode,
            "toolchain": configuration.metadata,
            "platform": platform.system(),
            "machine": platform.machine(),
            "python_abi": sysconfig.get_config_var("SOABI"),
            "pybind11_version": importlib.metadata.version("pybind11"),
        }
        generation_backend = "casadi"
    elif isinstance(target, targets.PythonTarget):
        metadata = {
            "backend": target.backend.name,
            "backend_options": dict(target.backend.options),
            "target": "python",
        }
        generation_backend = target.backend.name
    elif target in (targets.numpy, targets.jax, targets.casadi):
        metadata = {"backend": target.name, "backend_options": {}, "target": "python"}
        generation_backend = target.name
    else:
        raise TypeError(f"Unsupported compiler target: {target!r}")
    if generation_backend == "casadi":
        metadata["casadi_version"] = importlib.metadata.version("casadi")
    requirements = _requirements(
        program.plan._operator_calls_json(prune_unused=options.prune_unused),
        generation_backend,
    )
    codegen = Path(__file__).resolve().parent.parent / "codegen"
    # Include the numerical method definitions as well as generated ABI code.
    fingerprints = tuple(
        sorted(
            path
            for directory in (
                codegen,
                codegen.parent / "integrator",
                codegen.parent / "operators",
                codegen.parent / "_numeric",
            )
            for path in directory.rglob("*")
            if path.is_file()
            and path.suffix
            in (".py", ".jinja2", ".c", ".cpp", ".h", ".hpp", ".cmake", ".txt")
        )
    ) + (
        codegen.parent / "artifacts" / "description.py",
        codegen.parent / "artifacts" / "target.py",
        codegen.parent / "artifacts" / "casadi.py",
        codegen.parent / "model" / "operators.py",
        codegen.parent / "model" / "layout.py",
        codegen.parent / "model" / "analysis.py",
        codegen.parent / "model" / "initialization.py",
        codegen.parent / "artifacts" / "optimization.py",
        codegen.parent / "artifacts" / "generation.py",
        codegen.parent / "model" / "assets.py",
        codegen.parent / "compiler" / "_generation.py",
        Path(__file__),
        Path(__file__).with_name("_native.py"),
        Path(__file__).with_name("_cmake.py"),
    )
    return metadata, requirements, fingerprints
