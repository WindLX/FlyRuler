"""声明输入的数值转换、维度检查与常量 Signal 构造。

第三方数组只通过 NumPy 数组转换契约进入；不根据 shape/dtype 属性猜测支持范围。
转换后的值和元数据来自同一数组，原始数据的快照仍由既有载荷入口保存。
"""

import numpy as np
from numpy.typing import NDArray

from fly_ruler_core._core import PySignal, expr
from fly_ruler_core.model.types import Dimension


def _normalize_dim(dim: Dimension) -> tuple[int, ...]:
    """校验零至二维的非负整数维度，不解析字符串或截断浮点数。

    Args:
        dim: 单个 Python 整数，或由 Python 整数组成的 list/tuple；不接受 bool。

    Returns:
        原有存储约定的维度元组，保留空元组和零长度轴。

    Raises:
        TypeError: 含非整数、负数、超过两维或容器不受支持。
    """
    if isinstance(dim, int) and not isinstance(dim, bool):
        dims: tuple[int, ...] = (dim,)
    elif isinstance(dim, list | tuple):
        if any(not isinstance(item, int) or isinstance(item, bool) for item in dim):
            raise TypeError(
                "dimension entries must be integers, not bools or coerced values"
            )
        dims = tuple(dim)
    else:
        raise TypeError("dimension must be an int or tuple/list of ints, not bool")
    if len(dims) > 2:
        raise TypeError(
            "FlyRuler dimensions currently support only scalar/vector/matrix values"
        )
    if any(item < 0 for item in dims):
        raise TypeError("dimension entries must be non-negative")
    return dims


def _numeric_array(value: object) -> NDArray[np.generic]:
    """转换数值常量；字符串、复数、对象数组和不规则序列立即报错。

    数组提供者的 TypeError/ValueError 转换为声明输入错误，保留原异常原因。
    不检查有限性：普通常量的数值范围沿用原契约，资源有各自的有限值要求。
    """
    try:
        array = np.asarray(value)
    except (TypeError, ValueError) as error:
        raise TypeError(
            "declaration values must be regular numeric arrays, not ragged sequences"
        ) from error
    if array.dtype.kind not in "biuf":
        raise TypeError("declaration values require real or boolean numeric data")
    _normalize_dim(tuple(array.shape))
    return array


def _as_signal(value: object) -> PySignal:
    """原样返回 Signal，或一次转换数值常量后登记表达式。

    Args:
        value: Signal 或可转换为零至二维实数/布尔数组的数值常量。

    Returns:
        原 Signal 或具有一致 shape/dtype 的常量信号；载荷入口拥有数值快照。

    Raises:
        TypeError: 数值类型、秩或序列结构不受支持。
    """
    if isinstance(value, PySignal):
        return value
    array = _numeric_array(value)
    return expr(
        "const",
        array.item() if array.ndim == 0 else array,
        shape=tuple(array.shape) or (1,),
        dtype="Bool" if array.dtype.kind == "b" else "Float",
    )


def _normalize_default(
    value: object, *, declaration: str, dim: tuple[int, ...] | None
) -> tuple[object, tuple[int, ...]]:
    """校验三个可变空间共用的数值初值，保留显式 shape 和参数推断。"""
    if isinstance(value, PySignal):
        raise TypeError(
            f"{declaration} default must be a numeric constant, not a Signal"
        )
    try:
        array = np.asarray(value)
    except (TypeError, ValueError) as error:
        raise TypeError(
            f"{declaration} default must be a regular numeric array "
            "without ragged shapes"
        ) from error
    if array.dtype.kind not in "biuf":
        raise TypeError(f"{declaration} default must contain numeric values")
    if array.ndim > 2:
        raise TypeError("defaults support only scalar/vector/matrix values")
    shape = tuple(array.shape) or (1,)
    if dim is not None and shape != (dim or (1,)):
        raise ValueError(f"{declaration} default has shape {shape}, expected {dim}")
    normalized: object = array.item() if array.ndim == 0 else array
    return normalized, shape if dim is None else dim
