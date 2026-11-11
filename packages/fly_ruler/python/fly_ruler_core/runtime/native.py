from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
from pathlib import Path
from typing import Protocol, cast

import numpy as np

from fly_ruler_core._filesystem import filesystem_path, path_failure
from fly_ruler_core.model.description import ModelDescription
from fly_ruler_core.runtime.backend import CasadiDMArray, NumpyArray
from fly_ruler_core.runtime.functions import (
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


class _NativeFunctions(Protocol):
    def continuous_fn(
        self, t: NumpyArray, x: NumpyArray, xd: NumpyArray, u: NumpyArray, p: NumpyArray
    ) -> tuple[NumpyArray, NumpyArray, NumpyArray, NumpyArray]: ...

    def discrete_fn(
        self, t: NumpyArray, x: NumpyArray, xd: NumpyArray, u: NumpyArray, p: NumpyArray
    ) -> tuple[NumpyArray, NumpyArray, NumpyArray, NumpyArray]: ...

    def observe_fn(
        self, t: NumpyArray, x: NumpyArray, xd: NumpyArray, u: NumpyArray, p: NumpyArray
    ) -> NumpyArray: ...

    def constrain_fn(
        self, t: NumpyArray, x: NumpyArray, xd: NumpyArray, u: NumpyArray, p: NumpyArray
    ) -> NumpyArray: ...

    def flow_fn(
        self,
        t: NumpyArray,
        x: NumpyArray,
        xd: NumpyArray,
        u: NumpyArray,
        p: NumpyArray,
        duration: NumpyArray,
    ) -> NumpyArray: ...


class _NativeModule(_NativeFunctions, Protocol):
    def _initialize_resources(self, path: str) -> None: ...


class _NativeRuntimeFactory(Protocol):
    def _create_runtime(self) -> _NativeFunctions: ...


def load_native_functions(
    path: Path,
    description: ModelDescription,
    *,
    batch_size: int | None,
    default_p_fn: DefaultPFn[CasadiDMArray] | DefaultPFn[NumpyArray] | None = None,
    observe_available: bool = False,
    resource_abi: int = 0,
    resource_path: Path | None = None,
) -> RuntimeFunctions[NumpyArray]:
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
    module_path = str(filesystem_path(path))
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
            path_failure(error, stage="load_native_module", destination=path)
            raise
        extension = cast(_NativeModule, module)
        if resource_abi == 1:
            try:
                extension._initialize_resources(
                    "" if resource_path is None else str(resource_path)
                )
            except (RuntimeError, ValueError, OSError) as error:
                del sys.modules[module_name]
                path_failure(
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

    def host(value: object, expected: tuple[int, ...], label: str) -> NumpyArray:
        result = np.ascontiguousarray(np.asarray(value, dtype=np.float64))
        if result.shape != expected:
            raise ValueError(
                f"expected {label} with shape {expected}, got {result.shape}"
            )
        return result

    def shape(size: int) -> tuple[int, ...]:
        return (size,) if batch_size is None else (batch_size, size)

    def result_array(value: NumpyArray, size: int, label: str) -> NumpyArray:
        return normalize_native_output(value, size, batch_size, label)

    def continuous(
        t: object, x: object, xd: object, u: object, p: object
    ) -> ContinuousResult[NumpyArray]:
        x_values = host(x, shape(n_x), "x0")
        xd_values = host(xd, shape(n_xd), "xd0")
        u_values = host(u, shape(n_u), "u")
        p_values = host(p, shape(n_p), "p")
        values = native.continuous_fn(
            native_time_buffer(t, batch_size), x_values, xd_values, u_values, p_values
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
        x_values = host(x, shape(n_x), "x0")
        xd_values = host(xd, shape(n_xd), "xd0")
        u_values = host(u, shape(n_u), "u")
        p_values = host(p, shape(n_p), "p")
        values = native.discrete_fn(
            native_time_buffer(t, batch_size), x_values, xd_values, u_values, p_values
        )
        return DiscreteResult(
            result_array(values[0], n_x, "x_next"),
            result_array(values[1], n_xd, "xd_next"),
            result_array(values[2], n_y, "y"),
            result_array(values[3], n_e, "effects"),
        )

    def constrain(t: object, x: object, xd: object, u: object, p: object) -> NumpyArray:
        x_values = host(x, shape(n_x), "x0")
        xd_values = host(xd, shape(n_xd), "xd0")
        u_values = host(u, shape(n_u), "u")
        p_values = host(p, shape(n_p), "p")
        values = native.constrain_fn(
            native_time_buffer(t, batch_size), x_values, xd_values, u_values, p_values
        )
        return result_array(values, n_x, "constrain result")

    def observe(t: object, x: object, xd: object, u: object, p: object) -> NumpyArray:
        x_values = host(x, shape(n_x), "x0")
        xd_values = host(xd, shape(n_xd), "xd0")
        u_values = host(u, shape(n_u), "u")
        p_values = host(p, shape(n_p), "p")
        values = native.observe_fn(
            native_time_buffer(t, batch_size), x_values, xd_values, u_values, p_values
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
        x_values = host(x, shape(n_x), "x0")
        xd_values = host(xd, shape(n_xd), "xd0")
        u_values = host(u, shape(n_u), "u")
        p_values = host(p, shape(n_p), "p")
        values = native.flow_fn(
            flow_start_buffer(t0, batch_size),
            x_values,
            xd_values,
            u_values,
            p_values,
            flow_duration_buffer(duration_s, batch_size),
        )
        return result_array(values, n_x, "flow result")

    default_fn: DefaultPFn[NumpyArray] | None = None
    if default_p_fn is not None:

        def build_default_p() -> NumpyArray:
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


def shared_time_buffer(value: object) -> NumpyArray:
    scalar = np.asarray(value, dtype=np.float64)
    if scalar.ndim != 0:
        raise ValueError("native runtime time t0 must be a shared scalar")
    return np.ascontiguousarray(scalar.reshape(1))


def native_time_buffer(value: object, batch_size: int | None) -> NumpyArray:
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
        return shared_time_buffer(value)
    return batch_time_buffer(value, batch_size)


def batch_time_buffer(value: object, batch_size: int) -> NumpyArray:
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


def flow_start_buffer(value: object, batch_size: int | None) -> NumpyArray:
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


def flow_duration_buffer(value: object, batch_size: int | None) -> NumpyArray:
    """把可变时长流的时长规范化为 native 调用缓冲。

    标量目标接受标量并整理为形状 `(1,)`；批量目标的时长严格为 `(B, 1)`，
    以便 C 包装按行把 `duration[b]` 交给生成图，而不做强广播。

    Args:
        value: 标量或形状 `(B, 1)` 的逐行时长。
        batch_size: 批量大小；标量目标为 `None`。

    Returns:
        C 连续缓冲；标量目标为形状 `(1,)`。

    Raises:
        ValueError: 形状不符合目标约定时抛出。
    """
    raw = np.asarray(value, dtype=np.float64)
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


def normalize_native_output(
    value: object, size: int, batch_size: int | None, label: str
) -> NumpyArray:
    result = np.asarray(value, dtype=np.float64)
    expected = (size,) if batch_size is None else (batch_size, size)
    if result.shape != expected:
        raise ValueError(
            f"expected native {label} with shape {expected}, got {result.shape}"
        )
    return np.ascontiguousarray(result)
