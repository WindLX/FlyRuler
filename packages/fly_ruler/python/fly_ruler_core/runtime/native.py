"""绑定已编译的原生扩展，检查缓冲区 ABI 并维护每次绑定的独立工作区。"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
from pathlib import Path
from typing import Protocol, cast

import numpy as np

from fly_ruler_core._filesystem import _filesystem_path, _path_failure
from fly_ruler_core.model.layout import ModelLayout

from .backend import CasadiDMArray, NumpyArray
from .functions import (
    ConstrainFn,
    ContinuousResult,
    DefaultPFn,
    DiscreteFn,
    DiscreteResult,
    FlowFn,
    ObserveFn,
    RuntimeFunctions,
    StepFn,
)


def _native_array(value: object, expected: tuple[int, ...], label: str) -> NumpyArray:
    """把输入转成 C 连续 float64 数组，形状必须精确匹配 expected。"""
    result = np.ascontiguousarray(np.asarray(value, dtype=np.float64))
    if result.shape != expected:
        raise ValueError(f"expected {label} with shape {expected}, got {result.shape}")
    return result


class _NativeFunctions(Protocol):
    """编译模块或实例工作区的五类原生数值入口，输入为连续 float64 缓冲区。"""

    def continuous_fn(
        self, t: NumpyArray, x: NumpyArray, xd: NumpyArray, u: NumpyArray, p: NumpyArray
    ) -> tuple[NumpyArray, NumpyArray, NumpyArray, NumpyArray]:
        """按扁平 ABI 返回 xdot、xd_next、y、effects 四个数值缓冲区。"""
        ...

    def discrete_fn(
        self, t: NumpyArray, x: NumpyArray, xd: NumpyArray, u: NumpyArray, p: NumpyArray
    ) -> tuple[NumpyArray, NumpyArray, NumpyArray, NumpyArray]:
        """按固定模型步长返回 x_next、xd_next、y、effects 四个数值缓冲区。"""
        ...

    def observe_fn(
        self, t: NumpyArray, x: NumpyArray, xd: NumpyArray, u: NumpyArray, p: NumpyArray
    ) -> NumpyArray:
        """只返回当前输出缓冲区，不执行无关动力学或状态更新。"""
        ...

    def constrain_fn(
        self, t: NumpyArray, x: NumpyArray, xd: NumpyArray, u: NumpyArray, p: NumpyArray
    ) -> NumpyArray:
        """返回约束后的连续状态缓冲区，输入布局与模型描述一致。"""
        ...

    def flow_fn(
        self,
        t: NumpyArray,
        x: NumpyArray,
        xd: NumpyArray,
        u: NumpyArray,
        p: NumpyArray,
        duration: NumpyArray,
    ) -> NumpyArray:
        """按 duration 秒推进连续状态；离散状态及输入参数保持不变。"""
        ...


class _NativeModule(_NativeFunctions, Protocol):
    """持有共享只读资源初始化入口的原生扩展模块，不代表一个运行工作区。"""

    def _initialize_resources(self, path: str) -> None:
        """从指定资源文件初始化模块只读资源，随后创建实例工作区。"""
        ...


class _NativeRuntimeFactory(Protocol):
    """可创建独立原生工作区的扩展工厂，每次绑定获得独立可写存储。"""

    def _create_runtime(self) -> _NativeFunctions:
        """创建一个由当前绑定持有、不会与其他实例共享可写缓冲区的原生执行对象。"""
        ...


def _load_native_functions(
    path: Path,
    description: ModelLayout,
    *,
    batch_size: int | None,
    default_p_fn: DefaultPFn[CasadiDMArray] | DefaultPFn[NumpyArray] | None = None,
    observe_available: bool = False,
    resource_abi: int = 0,
    resource_path: Path | None = None,
) -> RuntimeFunctions[NumpyArray]:
    """加载已编译扩展，建立 ABI 校验及输出拷贝适配，不生成或重新构建代码。

    Args:
        path: 已编译扩展模块的绝对或可解析文件路径。
        description: 规范变量空间、维数及布局，用于检查实际输入和输出。
        batch_size: None 表示标量目标，否则是固定批大小。
        default_p_fn: 已有的参数默认值构造器；None 表示不提供默认入口。
        observe_available: 保存目标是否声明纯观测入口。
        resource_abi: 原生资源协议版本；None 表示无外置资源协议。
        resource_path: 资源文件路径，由声明的 resource_abi 决定是否需要。

    Returns:
        持有本次原生工作区的运行函数集合。

    Raises:
        ValueError: 资源协议、输入形状或输出 ABI 不符合保存契约。"""
    suffix = next(
        (
            suffix
            for suffix in importlib.machinery.EXTENSION_SUFFIXES
            if path.name.endswith(suffix)
        ),
        None,
    )
    if suffix is None:
        raise ValueError(
            f"native module path has no recognized extension suffix: {path}"
        )
    module_name = path.name[: -len(suffix)]
    module_path = str(_filesystem_path(path))
    module_spec = importlib.util.spec_from_file_location(module_name, module_path)
    if module_spec is None or module_spec.loader is None:
        raise RuntimeError(f"Failed to load native module from {path}")
    if resource_abi not in (0, 1):
        raise ValueError(f"Unsupported native resource ABI: {resource_abi}")
    module = sys.modules.get(module_name)
    if module is None:
        try:
            module = importlib.util.module_from_spec(module_spec)
            sys.modules[module_name] = module
            module_spec.loader.exec_module(module)
        except (ImportError, RuntimeError, ValueError, OSError) as error:
            sys.modules.pop(module_name, None)
            _path_failure(error, stage="load_native_module", destination=path)
            raise
        extension = cast(_NativeModule, module)
        if resource_abi == 1:
            try:
                extension._initialize_resources(
                    "" if resource_path is None else str(resource_path)
                )
            except (RuntimeError, ValueError, OSError) as error:
                del sys.modules[module_name]
                _path_failure(
                    error,
                    stage="load_native_resources",
                    destination=resource_path if resource_path is not None else path,
                )
                raise
    native = cast(_NativeFunctions, module)

    # Old artifacts retain their module-level ABI. New wrappers create an
    # independent execution context for every loaded model, sharing constants.
    runtime_abi = module.__dict__.get("NATIVE_RUNTIME_ABI", 0)
    if runtime_abi == 1:
        native = cast(_NativeRuntimeFactory, module)._create_runtime()
    elif runtime_abi != 0:
        raise ValueError(f"Unsupported native runtime ABI: {runtime_abi}")

    dimensions = description.spaces
    n_x = dimensions["x"].total_size
    n_xd = dimensions["xd"].total_size
    n_u = dimensions["u"].total_size
    n_p = dimensions["p"].total_size
    n_xdot = dimensions["xdot"].total_size
    n_y = dimensions["y"].total_size
    n_e = dimensions["effects"].total_size

    if batch_size is not None and batch_size < 1:
        raise ValueError("native batch_size must be at least 1")

    def shape(size: int) -> tuple[int, ...]:
        """为当前固定批大小生成变量 shape；标量目标不添加批轴。"""
        return (size,) if batch_size is None else (batch_size, size)

    def result_array(value: NumpyArray, size: int, label: str) -> NumpyArray:
        """按本次变量维数核对原生输出，并规范为 C 连续数组。"""
        return _normalize_native_output(value, size, batch_size, label)

    def continuous(
        t: object, x: object, xd: object, u: object, p: object
    ) -> ContinuousResult[NumpyArray]:
        """规范化输入缓冲区并求值连续入口，把原生输出拷贝为独立结果。"""
        x_values = _native_array(x, shape(n_x), "x0")
        xd_values = _native_array(xd, shape(n_xd), "xd0")
        u_values = _native_array(u, shape(n_u), "u")
        p_values = _native_array(p, shape(n_p), "p")
        values = native.continuous_fn(
            _native_time_buffer(t, batch_size), x_values, xd_values, u_values, p_values
        )
        return ContinuousResult(
            result_array(values[0], n_xdot, "xdot"),
            result_array(values[1], n_xd, "xd_next"),
            result_array(values[2], n_y, "y"),
            result_array(values[3], n_e, "effects"),
        )

    def discrete(
        t: object, x: object, xd: object, u: object, p: object
    ) -> DiscreteResult[NumpyArray]:
        """规范化输入并推进固定一步，返回不随下一次原生调用覆写的结果。"""
        x_values = _native_array(x, shape(n_x), "x0")
        xd_values = _native_array(xd, shape(n_xd), "xd0")
        u_values = _native_array(u, shape(n_u), "u")
        p_values = _native_array(p, shape(n_p), "p")
        values = native.discrete_fn(
            _native_time_buffer(t, batch_size), x_values, xd_values, u_values, p_values
        )
        return DiscreteResult(
            result_array(values[0], n_x, "x_next"),
            result_array(values[1], n_xd, "xd_next"),
            result_array(values[2], n_y, "y"),
            result_array(values[3], n_e, "effects"),
        )

    def constrain(t: object, x: object, xd: object, u: object, p: object) -> NumpyArray:
        """规范化当前状态与输入，返回已检查布局的约束后状态。"""
        x_values = _native_array(x, shape(n_x), "x0")
        xd_values = _native_array(xd, shape(n_xd), "xd0")
        u_values = _native_array(u, shape(n_u), "u")
        p_values = _native_array(p, shape(n_p), "p")
        values = native.constrain_fn(
            _native_time_buffer(t, batch_size), x_values, xd_values, u_values, p_values
        )
        return result_array(values, n_x, "constrain result")

    def observe(t: object, x: object, xd: object, u: object, p: object) -> NumpyArray:
        """检查保存能力与输入布局后只求当前输出，返回独立数值数组。"""
        x_values = _native_array(x, shape(n_x), "x0")
        xd_values = _native_array(xd, shape(n_xd), "xd0")
        u_values = _native_array(u, shape(n_u), "u")
        p_values = _native_array(p, shape(n_p), "p")
        values = native.observe_fn(
            _native_time_buffer(t, batch_size), x_values, xd_values, u_values, p_values
        )
        return result_array(values, n_y, "observe result")

    def flow(
        t0: object,
        x: object,
        xd: object,
        u: object,
        p: object,
        duration_s: object,
    ) -> NumpyArray:
        """按原生时间与时长 ABI 推进连续状态，检查结果维数并稳定输出所有权。"""
        x_values = _native_array(x, shape(n_x), "x0")
        xd_values = _native_array(xd, shape(n_xd), "xd0")
        u_values = _native_array(u, shape(n_u), "u")
        p_values = _native_array(p, shape(n_p), "p")
        values = native.flow_fn(
            _flow_start_buffer(t0, batch_size),
            x_values,
            xd_values,
            u_values,
            p_values,
            _flow_duration_buffer(duration_s, batch_size),
        )
        return result_array(values, n_x, "flow result")

    default_fn: DefaultPFn[NumpyArray] | None = None
    if default_p_fn is not None:

        def build_default_p() -> NumpyArray:
            """每次调用从默认值构造器取得数组，并按原生参数布局规范化。"""
            return np.ascontiguousarray(
                np.asarray(default_p_fn(), dtype=np.float64).reshape(-1)
            )

        default_fn = build_default_p

    return RuntimeFunctions(
        continuous_fn=cast(StepFn[NumpyArray], continuous),
        discrete_fn=cast(DiscreteFn[NumpyArray], discrete),
        constrain_fn=cast(ConstrainFn[NumpyArray], constrain),
        default_p_fn=default_fn,
        flow_fn=cast(FlowFn[NumpyArray], flow),
        observe_fn=cast(ObserveFn[NumpyArray], observe) if observe_available else None,
    )


def _shared_time_buffer(value: object) -> NumpyArray:
    """只接受标量共享时间，并构造原生入口要求的一个 float64 元素缓冲区。"""
    scalar = np.asarray(value, dtype=np.float64)
    if scalar.ndim != 0:
        raise ValueError("native runtime time t0 must be a shared scalar")
    return np.ascontiguousarray(scalar.reshape(1))


def _native_time_buffer(value: object, batch_size: int | None) -> NumpyArray:
    """把一步函数的时间规范化为 native 调用缓冲。

    标量目标只接受共享标量；批量目标接受共享标量（形状 `(1,)`）或逐行
    `(B, 1)` 时间，由 C 包装按缓冲长度逐行选取，共享标量被所有行复用。

    Args:
        value: 0 维标量或形状 `(B, 1)` 的逐行时间。
        batch_size: 批量大小；标量目标为 `None`。

    Returns:
        C 连续缓冲；共享标量为形状 `(1,)`。

    Raises:
        ValueError: 标量目标收到非标量，或批量目标形状不是共享标量或 `(B, 1)` 时抛出。
    """
    if batch_size is None:
        return _shared_time_buffer(value)
    return _batch_time_buffer(value, batch_size)


def _batch_time_buffer(value: object, batch_size: int) -> NumpyArray:
    """把批量一步函数的时间规范化为共享标量或逐行 `(B, 1)` 缓冲。

    Args:
        value: 0 维标量或形状 `(B, 1)` 的逐行时间。
        batch_size: 批量大小。

    Returns:
        C 连续缓冲；共享标量为形状 `(1,)`，逐行时间为 `(B, 1)`。

    Raises:
        ValueError: 既不是共享标量也不是 `(batch_size, 1)` 时抛出。
    """
    raw = np.asarray(value, dtype=np.float64)
    if raw.ndim == 0:
        return np.ascontiguousarray(raw.reshape(1))
    array = np.ascontiguousarray(raw)
    if array.shape != (batch_size, 1):
        raise ValueError(
            f"native batch time must be a shared scalar or ({batch_size}, 1), "
            f"got {array.shape}"
        )
    return array


def _flow_start_buffer(value: object, batch_size: int | None) -> NumpyArray:
    """把可变时长流的起点时间规范化为 native 调用缓冲。

    标量目标只接受共享标量，与固定步长连续函数一致。批量目标接受共享标量或
    逐行 `(B, 1)` 起点；逐行起点由 C 包装按行选取，共享标量则被所有行复用。

    Args:
        value: 0 维标量或形状 `(B, 1)` 的逐行起点时间。
        batch_size: 批量大小；标量目标为 `None`。

    Returns:
        C 连续缓冲；共享标量为形状 `(1,)`。

    Raises:
        ValueError: 标量目标收到非标量，或批量目标形状不是 `(B, 1)` 时抛出。
    """
    raw = np.asarray(value, dtype=np.float64)
    if raw.ndim == 0:
        return np.ascontiguousarray(raw.reshape(1))
    array = np.ascontiguousarray(raw)
    if batch_size is None or array.shape != (batch_size, 1):
        raise ValueError(
            "native flow t0 must be a shared scalar"
            if batch_size is None
            else f"native batch flow t0 must be a shared scalar or ({batch_size}, 1), "
            f"got {array.shape}"
        )
    return array


def _flow_duration_buffer(value: object, batch_size: int | None) -> NumpyArray:
    """把可变时长流的时长规范化为 native 调用缓冲。

    标量目标接受标量并整理为形状 `(1,)`；批量目标的时长严格为 `(B, 1)`，
    以便 C 包装按行把 `duration[b]` 交给生成图，而不做强广播。

    Args:
        value: 标量或形状 `(B, 1)` 的逐行时长。
        batch_size: 批量大小；标量目标为 `None`。

    Returns:
        C 连续缓冲；标量目标为形状 `(1,)`。

    Raises:
        ValueError: 形状不符或时长非有限／负值时抛出。
    """
    raw = np.asarray(value, dtype=np.float64)
    if not np.all(np.isfinite(raw)) or np.any(raw < 0.0):
        raise ValueError("flow duration_s must be finite and nonnegative")
    if batch_size is None:
        if raw.ndim == 0:
            return np.ascontiguousarray(raw.reshape(1))
        array = np.ascontiguousarray(raw)
        if array.shape == (1,):
            return array
        raise ValueError(
            f"native scalar flow duration must be a scalar, got {array.shape}"
        )
    array = np.ascontiguousarray(raw)
    if array.shape != (batch_size, 1):
        raise ValueError(
            f"native batch flow duration must have shape ({batch_size}, 1), "
            f"got {array.shape}"
        )
    return array


def _normalize_native_output(
    value: object, size: int, batch_size: int | None, label: str
) -> NumpyArray:
    """核对标量或固定批量输出形状，交付 C 连续 float64 数组。"""
    result = np.asarray(value, dtype=np.float64)
    expected = (size,) if batch_size is None else (batch_size, size)
    if result.shape != expected:
        raise ValueError(
            f"expected native {label} with shape {expected}, got {result.shape}"
        )
    return np.ascontiguousarray(result)
