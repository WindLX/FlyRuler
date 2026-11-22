"""编译阶段的语义身份、目标要求与实现指纹，不执行生成。"""

from __future__ import annotations

import hashlib
import importlib.metadata
import platform
import sysconfig
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import TYPE_CHECKING, cast

from fly_ruler_core import _core
from fly_ruler_core.artifacts.manifest import _SCHEMA_VERSION
from fly_ruler_core.artifacts.store import _ArtifactStore
from fly_ruler_core.artifacts.target import NativeAbi, NativeOptions, TargetKind
from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.model.declaration import ModelDeclaration
from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.operators._requirements import _operator_inputs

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


@dataclass(frozen=True)
class _TargetInputs:
    """缓存身份的计算输入；只有有效设置属于交付给绑定方的契约。"""

    kind: TargetKind
    backend: str
    options: Mapping[str, str]
    native: NativeOptions | None
    abi: NativeAbi | None
    history: Mapping[str, object]
    operator_fingerprint: list[dict[str, object]]
    fingerprints: tuple[Path, ...]

    def platform_metadata(self) -> dict[str, object]:
        """投影有效设置与 ABI，使用既定的磁盘字段。"""
        data: dict[str, object] = {
            "target": self.kind.value,
            "backend": self.backend,
            "backend_options": dict(self.options),
        }
        if self.native is not None and self.abi is not None:
            data.update(
                target_config=asdict(self.native),
                batch_size=self.native.batch_size,
                denormal_mode=self.native.denormal_mode,
                **asdict(self.abi),
            )
        return data


def _target_inputs(
    program: ModelProgram,
    target: object,
    options: CompileOptions,
    configuration: _NativeConfiguration | None,
) -> _TargetInputs:
    """解析本次生成身份，不装载数值执行适配器。"""
    from fly_ruler_core import targets

    native = None
    abi = None
    history: dict[str, object] = {}
    backend_options: Mapping[str, str] = {}
    if isinstance(target, targets.NativeTarget | targets.NativeBatchTarget):
        batch = (
            target.batch_size if isinstance(target, targets.NativeBatchTarget) else None
        )
        assert configuration is not None
        kind = TargetKind.NATIVE_BATCH if batch is not None else TargetKind.NATIVE
        backend = "numpy"
        native = NativeOptions(
            batch,
            target.num_threads
            if isinstance(target, targets.NativeBatchTarget)
            else None,
            target.build_type,
            target.resource_mode,
            target.denormal_mode,
        )
        abi = NativeAbi(
            platform.system(), platform.machine(), sysconfig.get_config_var("SOABI")
        )
        history.update(
            toolchain=configuration.metadata,
            pybind11_version=importlib.metadata.version("pybind11"),
        )
        generation_backend = "casadi"
    elif isinstance(target, targets.PythonTarget):
        kind = TargetKind.PYTHON
        backend = generation_backend = target.backend.name
        backend_options = target.backend.options
    elif target in (targets.numpy, targets.jax, targets.casadi):
        kind = TargetKind.PYTHON
        backend = generation_backend = target.name
    else:
        raise TypeError(f"Unsupported compiler target: {target!r}")
    if generation_backend == "casadi":
        history["casadi_version"] = importlib.metadata.version("casadi")
    _, operator_fingerprint = _operator_inputs(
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
    return _TargetInputs(
        kind,
        backend,
        backend_options,
        native,
        abi,
        history,
        operator_fingerprint,
        fingerprints,
    )
