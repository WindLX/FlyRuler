"""绑定已有目标文件并创建执行实例。"""

from __future__ import annotations

import json
import platform
import sysconfig
from pathlib import Path
from typing import overload

from fly_ruler_core.artifacts.target import NativeAbi, TargetKind, TargetProgram

from .backend import JaxArray, NumpyArray
from .batch import BatchModel
from .bound import BoundProgram
from .instance import CasadiModel, NativeModel, RuntimeInstance
from .protocols import BackendRuntime

__all__ = ["bind", "LoadedRuntime"]

type LoadedRuntime = (
    RuntimeInstance[NumpyArray]
    | RuntimeInstance[JaxArray]
    | CasadiModel
    | NativeModel
    | BatchModel[NumpyArray]
)


@overload
def bind[ArrayT](
    value: str | Path | TargetProgram[object], *, backend: BackendRuntime[ArrayT]
) -> RuntimeInstance[ArrayT]: ...
@overload
def bind(value: TargetProgram[None]) -> LoadedRuntime: ...
@overload
def bind[RuntimeT](value: TargetProgram[RuntimeT]) -> RuntimeT: ...
@overload
def bind(value: str | Path) -> LoadedRuntime: ...
def bind[ArrayT](
    value: str | Path | TargetProgram[object],
    *,
    backend: BackendRuntime[ArrayT] | None = None,
) -> object:
    """将已有目标程序或保存路径绑定为可执行实例。

    Args:
        value: 目标程序、保存的目标目录或 manifest 路径。
        backend: 自定义 Python 目标的执行提供者；名称和数值选项须与保存目标一致。

    Returns:
        拥有独立执行资源、并保留目标文件闭包的运行实例。

    Raises:
        ValueError: 目标文件、提供者、依赖或 ABI 不匹配。
        FileNotFoundError: 所需生成文件缺失。
    """
    from fly_ruler_core.artifacts.codec import _read_target
    from fly_ruler_core.runtime import providers

    target = value if isinstance(value, TargetProgram) else _read_target(value)
    if backend is not None:
        if target.description.kind is not TargetKind.PYTHON:
            raise ValueError(
                "An explicit Python runtime cannot replace a native target"
            )
        from fly_ruler_core.artifacts.types import ArtifactFile
        from fly_ruler_core.operators._requirements import _validate_requirements

        if ArtifactFile.CASADI_FUNCTION_GRAPH not in target.artifact.files:
            _validate_requirements(target.description.operator_requirements)
        return _python_model(target, backend)
    if target.description.kind in (TargetKind.NATIVE, TargetKind.NATIVE_BATCH):
        return _native_model(target)
    if target.description.backend == "numpy":
        return _python_model(target, providers.numpy)
    if target.description.backend == "jax":
        return _python_model(target, providers.jax)
    if target.description.backend == "casadi":
        bound = providers.casadi.bind(target)
        return CasadiModel(
            _target_program=target, bound=bound, backend=providers.casadi
        )
    raise ValueError(f"No runtime provider supplied for {target.description.backend!r}")


def _python_model[ArrayT](
    target: TargetProgram[object], backend: BackendRuntime[ArrayT]
) -> RuntimeInstance[ArrayT]:
    """核对目标与执行提供者的名称及数值选项，创建拥有独立绑定函数的实例。"""
    if target.description.backend != backend.name or dict(
        target.description.backend_options
    ) != dict(backend.options):
        raise ValueError(
            "Target backend name/options do not match the supplied runtime provider"
        )
    return RuntimeInstance(
        _target_program=target, bound=backend.bind(target), backend=backend
    )


def _native_model(
    target: TargetProgram[object],
) -> NativeModel | BatchModel[NumpyArray]:
    """验证本机 ABI 与资源协议，加载已编译模块并选择标量或固定批量运行视图。"""
    from fly_ruler_core.artifacts.types import ArtifactFile
    from fly_ruler_core.runtime import providers

    from .native import _load_native_functions

    host = NativeAbi(
        platform.system(), platform.machine(), sysconfig.get_config_var("SOABI")
    )
    if target.description.abi != host:
        raise ValueError(
            f"Native target ABI {target.description.abi} is incompatible "
            f"with this environment: {host}"
        )
    descriptor_path = target.artifact.files.get(
        ArtifactFile.NATIVE_RESOURCE_DESCRIPTION
    )
    if descriptor_path is not None:
        descriptor = json.loads(descriptor_path.read_text(encoding="utf-8"))
        if (
            not isinstance(descriptor, dict)
            or descriptor.get("abi_version") != 1
            or descriptor.get("layout_version") != 1
        ):
            raise ValueError("Unsupported native resource ABI/layout version")
    program = target.program
    defaults = program.initialization.vector("p")

    def default_p() -> NumpyArray:
        """返回独立的宿主参数默认值副本，不把保存默认数组作为可写状态共享。"""
        return defaults.copy()

    functions = _load_native_functions(
        target.artifact.file(ArtifactFile.NATIVE_MODULE),
        program.layout,
        batch_size=target.description.batch_size,
        default_p_fn=default_p,
        observe_available=target.description.observe_available,
        resource_abi=1 if descriptor_path is not None else 0,
        resource_path=target.artifact.files.get(ArtifactFile.NATIVE_RESOURCES),
    )
    bound = BoundProgram(functions)
    if target.description.kind is TargetKind.NATIVE_BATCH:
        return BatchModel(_target_program=target, bound=bound, backend=providers.numpy)
    return NativeModel(_target_program=target, bound=bound, backend=providers.numpy)
