"""有类型的标量算术与普通数值序列适配。

只把纯数值 Sequence 转成 float64 NumPy 数组；Signal 与后端原生对象
通过算术 Protocol 保持原有计算、设备与微分语义，不进行宿主转换。
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, overload

import numpy as np
from numpy.typing import NDArray

__all__ = [
    "RealSequence",
    "SupportsMultiply",
    "SupportsDivide",
    "SupportsAdd",
    "SupportsSubtract",
    "multiply",
    "divide",
    "add",
    "subtract",
]


type RealSequence = Sequence[float | RealSequence]
"""由实数或嵌套实数序列组成的规则序列；字符串不属于数值序列。"""


class SupportsMultiply[R](Protocol):
    """与浮点常量进行运算并返回 R 的对象。"""

    def __mul__(self, value: float, /) -> R:
        """返回算术结果，不要求结果类型等于输入类型。"""
        ...


class SupportsDivide[R](Protocol):
    """与浮点常量进行运算并返回 R 的对象。"""

    def __truediv__(self, value: float, /) -> R:
        """返回算术结果，不要求结果类型等于输入类型。"""
        ...


class SupportsAdd[R](Protocol):
    """与浮点常量进行运算并返回 R 的对象。"""

    def __add__(self, value: float, /) -> R:
        """返回算术结果，不要求结果类型等于输入类型。"""
        ...


class SupportsSubtract[R](Protocol):
    """与浮点常量进行运算并返回 R 的对象。"""

    def __sub__(self, value: float, /) -> R:
        """返回算术结果，不要求结果类型等于输入类型。"""
        ...


def _sequence_data(value: Sequence[object]) -> list[float | RealSequence]:
    """验证并物化普通实数序列，拒绝符号值、字符串和混合后端对象。"""
    if isinstance(value, str | bytes | bytearray):
        raise TypeError("expected a real numeric sequence, not text or bytes")
    result: list[float | RealSequence] = []
    for item in value:
        if isinstance(item, int | float | np.integer | np.floating):
            result.append(float(item))
        elif isinstance(item, Sequence):
            result.append(_sequence_data(item))
        else:
            raise TypeError(
                f"expected real numbers in sequence, got {type(item).__name__}"
            )
    return result


@overload
def multiply(value: float, constant: float) -> float: ...


@overload
def multiply(value: RealSequence, constant: float) -> NDArray[np.float64]: ...


@overload
def multiply[R](value: SupportsMultiply[R], constant: float) -> R: ...


def multiply[R](
    value: float | RealSequence | SupportsMultiply[R], constant: float
) -> float | NDArray[np.float64] | R:
    """执行逐元素算术，只对普通数值序列进行数组化。

    Args:
        value: Python 实数、规则实数序列或支持相应运算的原生对象。
        constant: 运算右侧的浮点常量。

    Returns:
        标量返回 float，序列返回 float64 数组；其他输入返回其原生算术结果。

    Raises:
        TypeError: 序列包含字符串、符号或其他非实数元素。
        ValueError: 嵌套序列形状不规则。
    """
    if isinstance(value, int | float) and not isinstance(value, np.generic):
        return float(value) * constant
    if isinstance(value, Sequence):
        return np.asarray(_sequence_data(value), dtype=np.float64) * constant
    return value * constant


@overload
def divide(value: float, constant: float) -> float: ...


@overload
def divide(value: RealSequence, constant: float) -> NDArray[np.float64]: ...


@overload
def divide[R](value: SupportsDivide[R], constant: float) -> R: ...


def divide[R](
    value: float | RealSequence | SupportsDivide[R], constant: float
) -> float | NDArray[np.float64] | R:
    """执行逐元素算术，只对普通数值序列进行数组化。

    Args:
        value: Python 实数、规则实数序列或支持相应运算的原生对象。
        constant: 运算右侧的浮点常量。

    Returns:
        标量返回 float，序列返回 float64 数组；其他输入返回其原生算术结果。

    Raises:
        TypeError: 序列包含字符串、符号或其他非实数元素。
        ValueError: 嵌套序列形状不规则。
    """
    if isinstance(value, int | float) and not isinstance(value, np.generic):
        return float(value) / constant
    if isinstance(value, Sequence):
        return np.asarray(_sequence_data(value), dtype=np.float64) / constant
    return value / constant


@overload
def add(value: float, constant: float) -> float: ...


@overload
def add(value: RealSequence, constant: float) -> NDArray[np.float64]: ...


@overload
def add[R](value: SupportsAdd[R], constant: float) -> R: ...


def add[R](
    value: float | RealSequence | SupportsAdd[R], constant: float
) -> float | NDArray[np.float64] | R:
    """执行逐元素算术，只对普通数值序列进行数组化。

    Args:
        value: Python 实数、规则实数序列或支持相应运算的原生对象。
        constant: 运算右侧的浮点常量。

    Returns:
        标量返回 float，序列返回 float64 数组；其他输入返回其原生算术结果。

    Raises:
        TypeError: 序列包含字符串、符号或其他非实数元素。
        ValueError: 嵌套序列形状不规则。
    """
    if isinstance(value, int | float) and not isinstance(value, np.generic):
        return float(value) + constant
    if isinstance(value, Sequence):
        return np.asarray(_sequence_data(value), dtype=np.float64) + constant
    return value + constant


@overload
def subtract(value: float, constant: float) -> float: ...


@overload
def subtract(value: RealSequence, constant: float) -> NDArray[np.float64]: ...


@overload
def subtract[R](value: SupportsSubtract[R], constant: float) -> R: ...


def subtract[R](
    value: float | RealSequence | SupportsSubtract[R], constant: float
) -> float | NDArray[np.float64] | R:
    """执行逐元素算术，只对普通数值序列进行数组化。

    Args:
        value: Python 实数、规则实数序列或支持相应运算的原生对象。
        constant: 运算右侧的浮点常量。

    Returns:
        标量返回 float，序列返回 float64 数组；其他输入返回其原生算术结果。

    Raises:
        TypeError: 序列包含字符串、符号或其他非实数元素。
        ValueError: 嵌套序列形状不规则。
    """
    if isinstance(value, int | float) and not isinstance(value, np.generic):
        return float(value) - constant
    if isinstance(value, Sequence):
        return np.asarray(_sequence_data(value), dtype=np.float64) - constant
    return value - constant
