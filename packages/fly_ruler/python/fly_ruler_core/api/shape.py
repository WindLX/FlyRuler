"""公开声明与数学 API 共用的 shape 与 dtype 辅助工具。

把用户传入的维度、标量和数组字面量统一成 FFI 可接受的 `tuple[int, ...]`
与公开 `DType`，供声明函数和 `fr.math` 在写入 builder 之前调用。
"""

from __future__ import annotations

from typing import Any

import numpy as np

from fly_ruler_core._core import PySignal, expr
from fly_ruler_core.model.types import Dimension, DType

type ScalarLike = int | float | bool
type ArrayLike = list[object] | tuple[object, ...]
# 公开声明值有意接受 NumPy/JAX/CasADi 数组以及
# 其他后端原生容器。这些库除运行时的 `shape`/`dtype`
# 内省外，没有可供复用的静态协议。
type DeclValue = Any


def normalize_dim(dim: Dimension) -> tuple[int, ...]:
    """把公开维度写法归一化为 FFI 可接受的整数元组。

    Args:
        dim: 维度，支持单个非负 int 或由 int 组成的 list/tuple。

    Returns:
        tuple[int, ...]: 归一化后的维度元组，最多两维。

    Raises:
        TypeError: 维度类型不受支持、超过两维或包含负数时抛出。
    """
    if isinstance(dim, int):
        dims: tuple[int, ...] = (dim,)
    elif isinstance(dim, list | tuple):
        dims = tuple(int(item) for item in dim)
    else:
        msg = f"dimension must be an int or tuple/list of ints, got {type(dim)!r}"
        raise TypeError(msg)

    if len(dims) > 2:
        msg = "FlyRuler dimensions currently support only scalar/vector/matrix values"
        raise TypeError(msg)
    if any(item < 0 for item in dims):
        raise TypeError("dimension entries must be non-negative")
    return dims


def infer_sequence_dim(value: list[object] | tuple[object, ...]) -> tuple[int, ...]:
    """从嵌套的 Python 序列推断维度。

    Args:
        value: 要推断维度的嵌套序列。

    Returns:
        tuple[int, ...]: 推断出的维度元组。

    Raises:
        TypeError: 嵌套序列不规则时抛出。
    """
    if not value:
        return (0,)

    child_dims = [infer_dim(item) for item in value]
    first = child_dims[0]
    if any(dim != first for dim in child_dims[1:]):
        raise TypeError("cannot infer dimension from ragged nested sequence")

    if first == (1,):
        return (len(value),)
    return normalize_dim((len(value), *first))


def infer_dim(value: object) -> tuple[int, ...]:
    """从声明值或参数默认值推断维度。

    Args:
        value: 用于推断的 `PySignal`、带 `shape` 的数组或 Python 字面量。

    Returns:
        tuple[int, ...]: 推断出的维度元组，无法判断时返回 `(1,)`。
    """
    if isinstance(value, PySignal):
        return normalize_dim(value.dim)

    shape = getattr(value, "shape", None)
    if shape is not None:
        dims = tuple(int(item) for item in shape)
        return normalize_dim(dims or (1,))

    if isinstance(value, list | tuple):
        try:
            array = np.asarray(value)
        except (TypeError, ValueError):
            return infer_sequence_dim(value)
        if array.dtype.kind in "biufc":
            return normalize_dim(tuple(array.shape) or (1,))
        return infer_sequence_dim(value)

    return (1,)


def infer_dtype(value: object) -> DType:
    """从声明值推断公开 `DType`。

    Args:
        value: 用于推断的 `PySignal`、带 `dtype` 的数组或 Python 字面量。

    Returns:
        DType: 布尔值推断为 `"Bool"`，其余情况推断为 `"Float"`。
    """
    if isinstance(value, PySignal):
        return value.dtype  # type: ignore[return-value]

    dtype = getattr(value, "dtype", None)
    dtype_kind = getattr(dtype, "kind", "")
    if dtype_kind == "b":
        return "Bool"

    if isinstance(value, bool):
        return "Bool"

    if isinstance(value, list | tuple):
        child_dtypes = [infer_dtype(item) for item in value]
        if child_dtypes and all(child_dtype == "Bool" for child_dtype in child_dtypes):
            return "Bool"

    return "Float"


def as_signal(value: DeclValue) -> PySignal:
    """把 Python 字面量包装为常量 `PySignal` 表达式。

    Args:
        value: 已经是 `PySignal` 时原样返回，否则按字面量构造常量信号。

    Returns:
        PySignal: 可供声明函数与数学运算使用的信号表达式。
    """
    if isinstance(value, PySignal):
        return value
    return expr("const", value, shape=infer_dim(value), dtype=infer_dtype(value))
