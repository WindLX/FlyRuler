from __future__ import annotations

import importlib.machinery
import importlib.util
import sys
from pathlib import Path
from typing import Protocol, cast

import numpy as np

from .backend import CasadiDMArray, NumpyArray
from .functions import (
    ConstrainFn,
    ContinuousResult,
    DefaultPFn,
    DiscreteFn,
    DiscreteResult,
    RuntimeFunctions,
    StepFn,
)
from .model import ModelDescription


class _NativeModule(Protocol):
    def continuous_fn(
        self, t: NumpyArray, x: NumpyArray, xd: NumpyArray, u: NumpyArray, p: NumpyArray
    ) -> tuple[NumpyArray, NumpyArray, NumpyArray, NumpyArray]: ...

    def discrete_fn(
        self, t: NumpyArray, x: NumpyArray, xd: NumpyArray, u: NumpyArray, p: NumpyArray
    ) -> tuple[NumpyArray, NumpyArray, NumpyArray, NumpyArray]: ...

    def constrain_fn(
        self, t: NumpyArray, x: NumpyArray, xd: NumpyArray, u: NumpyArray, p: NumpyArray
    ) -> NumpyArray: ...


def load_native_functions(
    path: Path,
    description: ModelDescription,
    *,
    batch_size: int | None,
    default_p_fn: DefaultPFn[CasadiDMArray] | DefaultPFn[NumpyArray] | None = None,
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
    module_spec = importlib.util.spec_from_file_location(module_name, path)
    if module_spec is None or module_spec.loader is None:
        raise RuntimeError(f"Failed to load native module from {path}")
    module = importlib.util.module_from_spec(module_spec)
    sys.modules[module_name] = module
    module_spec.loader.exec_module(module)
    native = cast(_NativeModule, module)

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
            shared_time_buffer(t), x_values, xd_values, u_values, p_values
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
            shared_time_buffer(t), x_values, xd_values, u_values, p_values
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
            shared_time_buffer(t), x_values, xd_values, u_values, p_values
        )
        return result_array(values, n_x, "constrain result")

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
    )


def shared_time_buffer(value: object) -> NumpyArray:
    scalar = np.asarray(value, dtype=np.float64)
    if scalar.ndim != 0:
        raise ValueError("native runtime time t0 must be a shared scalar")
    return np.ascontiguousarray(scalar.reshape(1))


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
