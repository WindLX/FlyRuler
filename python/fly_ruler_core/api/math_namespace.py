"""
fr.math 数学运算命名空间
=======================

通过 ``fr.math`` 访问的符号数学操作集合。

所有操作接受 ``PySignal`` 或 Python 字面量（int / float / list / ndarray），
返回表达式 ``PySignal``，在 CodeGen 阶段 lower 为
对应后端的 Python 源码（``np.*`` / ``ca.*`` / ``jnp.*``）。

每一类操作：
- 创建: vector / matrix / scalar / zeros / ones / eye / zeros_like / ones_like
- 形状: reshape / concatenate / stack / flatten /
        split / squeeze / unsqueeze / expand_dims
- 三角: sin / cos / tan / asin / acos / atan / atan2
- 双曲: sinh / cosh / tanh / asinh / acosh / atanh
- 指数/对数: exp / log / log10 / sqrt / power
- 正则化: smooth_abs / smooth_norm / smooth_positive / smooth_clip /
          regularized_divide / smooth_sqrt
- 取整: ceil / floor / round / abs / sign
- 比较: max / min / clip
- 线性代数: matmul / transpose / dot / cross / hadamard / norm
- 矩阵分解: det / inv / solve
- 逻辑: if_else / where / logic_and / logic_or / logic_not
- 归约: sum / mean / prod / max_reduce / min_reduce / argmax / argmin
- 索引: get_at / update_at / add_at
- 高级: polyval / stop_gradient / ste / custom_call
- 角度: radians / degrees
"""

from __future__ import annotations

import warnings
from collections.abc import Sequence
from math import isfinite
from typing import TypeAlias

import numpy as np
from numpy.typing import ArrayLike

from .._core import PySignal, expr
from ..basic import Dimension
from ..payloads import DEFAULT_EXTERNALIZE_THRESHOLD
from .shape import as_signal, normalize_dim

# -- Acceptable operand types for math operations --------------------------
# Most math ops accept PySignal (for lazy symbolic tracing) or plain Python
# literals (int / float / list / tuple / ndarray) that get coerced at the
# FFI boundary.
_ArrayLike: TypeAlias = ArrayLike
_MathOperand: TypeAlias = PySignal | ArrayLike
# ``numpy.typing.ArrayLike`` intentionally excludes symbolic ``PySignal``
# objects nested inside Python containers.  ``vector`` and ``matrix`` are also
# the public constructors for dynamic symbolic arrays, so their boundary must
# accept sequences such as ``[signal[0], signal[1]]`` and nested matrix rows.
# ``Sequence[object]`` is covariant, unlike ``list[object]``, and therefore
# describes those containers without weakening the rest of the math API.
_ArrayConstructorInput: TypeAlias = ArrayLike | Sequence[object]


class MathNamespace:
    """
    数学运算命名空间，通过 ``fr.math`` 访问。
    """

    @staticmethod
    def _warn_large_literal(data: _ArrayConstructorInput, *, op: str) -> None:
        try:
            array = np.asarray(data)
        except (TypeError, ValueError):
            return
        if array.ndim > 0 and array.size > DEFAULT_EXTERNALIZE_THRESHOLD:
            warnings.warn(
                f"{op} received a literal with {array.size} elements; "
                "large expression literals are embedded in generated source. "
                "Prefer fr.param(default=...) or fr.resource.interpolator(...) "
                "for externalized payloads.",
                RuntimeWarning,
                stacklevel=3,
            )

    @staticmethod
    def _positive_epsilon(epsilon: float) -> float:
        if not isfinite(epsilon) or epsilon <= 0.0:
            raise ValueError("epsilon must be positive and finite")
        return epsilon

    # ---- 创建 ----

    def vector(self, data: _ArrayConstructorInput) -> PySignal:
        """将 Python 一维数组转换为后端向量。"""
        MathNamespace._warn_large_literal(data, op="fr.math.vector")
        return expr("vector", data)

    def matrix(self, data: _ArrayConstructorInput) -> PySignal:
        """将 Python 二维数组转换为后端矩阵。"""
        MathNamespace._warn_large_literal(data, op="fr.math.matrix")
        return expr("matrix", data)

    def scalar(self, value: float) -> PySignal:
        """将 Python 浮点数转换为后端标量。"""
        return expr("scalar", value)

    def zeros(self, shape: Dimension) -> PySignal:
        """创建 shape 形状的全零张量。"""
        dim = normalize_dim(shape)
        return expr("zeros", dim, shape=dim)

    def zeros_like(self, x: _MathOperand) -> PySignal:
        """创建与 x 同形状的全零张量。"""
        return expr("zeros_like", x)

    def ones(self, shape: Dimension) -> PySignal:
        """创建 shape 形状的全一张量。"""
        dim = normalize_dim(shape)
        return expr("ones", dim, shape=dim)

    def ones_like(self, x: _MathOperand) -> PySignal:
        """创建与 x 同形状的全一张量。"""
        return expr("ones_like", x)

    def eye(self, n: int) -> PySignal:
        """创建 n×n 单位矩阵。"""
        return expr("eye", n, shape=(n, n))

    # ---- 形状操作 ----

    def reshape(self, x: _MathOperand, shape: Dimension) -> PySignal:
        """将 x 重塑为 shape 形状。"""
        dim = normalize_dim(shape)
        return expr("reshape", x, dim, shape=dim)

    def concatenate(self, arrays: list[_MathOperand], axis: int = 0) -> PySignal:
        """沿指定轴连接一组数组。"""
        return expr("concatenate", arrays, axis=axis)

    def stack(self, arrays: list[_MathOperand], axis: int = 0) -> PySignal:
        """沿新轴堆叠一组数组。"""
        return expr("stack", arrays, axis=axis)

    def flatten(self, x: _MathOperand) -> PySignal:
        """展平为一维数组。"""
        return expr("flatten", x)

    def split(
        self, x: _MathOperand, indices_or_sections: int | list[int], axis: int = 0
    ) -> tuple[PySignal, ...]:
        """沿静态边界拆分 vector 或 matrix。

        ``split`` 是声明层便利 API，而不是持久 IR operation。构图时已经知道
        storage shape 和分片边界，因此每个结果直接表示为 typed ``getitem``
        slice。这样无需给单输出 ``ExprNode`` 引入多输出语义，所有 backend 也
        自然复用同一套索引 lowering。
        """
        signal = as_signal(x)
        shape = tuple(signal.dim)
        rank = len(shape)
        if rank not in (1, 2):
            raise ValueError(f"split requires vector or matrix storage, got {shape}")

        if isinstance(axis, bool) or not isinstance(axis, int):
            raise TypeError("split axis must be an integer")
        normalized_axis = axis + rank if axis < 0 else axis
        if normalized_axis < 0 or normalized_axis >= rank:
            raise ValueError(f"axis {axis} is out of bounds for storage rank {rank}")
        axis_size = shape[normalized_axis]

        if isinstance(indices_or_sections, bool):
            raise TypeError("indices_or_sections must be an int or list of ints")
        if isinstance(indices_or_sections, int):
            if indices_or_sections <= 0:
                raise ValueError("number of split sections must be positive")
            if axis_size % indices_or_sections != 0:
                raise ValueError(
                    f"axis length {axis_size} is not divisible by "
                    f"{indices_or_sections} sections"
                )
            section_size = axis_size // indices_or_sections
            boundaries = [
                section_size * index for index in range(1, indices_or_sections)
            ]
        elif isinstance(indices_or_sections, list):
            if any(
                isinstance(boundary, bool) or not isinstance(boundary, int)
                for boundary in indices_or_sections
            ):
                raise TypeError("split boundaries must all be integers")
            # NumPy treats explicit indices as slice stops: negative values are
            # relative to the axis end and all values are clipped. Boundaries
            # intentionally remain non-monotonic, so backward ranges become
            # empty slices instead of being silently reordered.
            boundaries = [
                min(
                    axis_size,
                    max(0, boundary + axis_size if boundary < 0 else boundary),
                )
                for boundary in indices_or_sections
            ]
        else:
            raise TypeError("indices_or_sections must be an int or list of ints")

        slices = tuple(
            slice(start, stop)
            for start, stop in zip(
                [0, *boundaries], [*boundaries, axis_size], strict=True
            )
        )
        if rank == 1:
            return tuple(signal[item] for item in slices)
        if normalized_axis == 0:
            return tuple(signal[item, :] for item in slices)
        return tuple(signal[:, item] for item in slices)

    def squeeze(self, x: _MathOperand, axis: int | None = None) -> PySignal:
        """删除长度为 1 的维度。"""
        return expr("squeeze", x, axis=axis)

    def unsqueeze(self, x: _MathOperand, axis: int) -> PySignal:
        """在指定位置插入一个长度为 1 的维度。"""
        return expr("unsqueeze", x, axis=axis)

    def expand_dims(self, x: _MathOperand, axis: int) -> PySignal:
        """在指定位置扩展一个维度。"""
        return expr("expand_dims", x, axis=axis)

    # ---- 三角函数 ----

    def sin(self, x: _MathOperand) -> PySignal:
        return expr("sin", x)

    def cos(self, x: _MathOperand) -> PySignal:
        return expr("cos", x)

    def tan(self, x: _MathOperand) -> PySignal:
        return expr("tan", x)

    def asin(self, x: _MathOperand) -> PySignal:
        return expr("asin", x)

    def acos(self, x: _MathOperand) -> PySignal:
        return expr("acos", x)

    def atan(self, x: _MathOperand) -> PySignal:
        return expr("atan", x)

    def atan2(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        return expr("atan2", x, y)

    # ---- 双曲函数 ----

    def sinh(self, x: _MathOperand) -> PySignal:
        return expr("sinh", x)

    def cosh(self, x: _MathOperand) -> PySignal:
        return expr("cosh", x)

    def tanh(self, x: _MathOperand) -> PySignal:
        return expr("tanh", x)

    def asinh(self, x: _MathOperand) -> PySignal:
        return expr("asinh", x)

    def acosh(self, x: _MathOperand) -> PySignal:
        return expr("acosh", x)

    def atanh(self, x: _MathOperand) -> PySignal:
        return expr("atanh", x)

    # ---- 指数 / 对数 ----

    def exp(self, x: _MathOperand) -> PySignal:
        return expr("exp", x)

    def log(self, x: _MathOperand) -> PySignal:
        return expr("log", x)

    def log10(self, x: _MathOperand) -> PySignal:
        return expr("log10", x)

    def sqrt(self, x: _MathOperand) -> PySignal:
        return expr("sqrt", x)

    def smooth_abs(self, x: _MathOperand, *, epsilon: float) -> PySignal:
        """Smooth ``abs(x)`` with a scale expressed in the same unit as ``x``."""
        return expr("smooth_abs", x, MathNamespace._positive_epsilon(epsilon))

    def smooth_norm(self, x: _MathOperand, *, epsilon: float) -> PySignal:
        """Smooth Euclidean norm with a positive, unit-aware scale."""
        return expr("smooth_norm", x, MathNamespace._positive_epsilon(epsilon))

    def smooth_positive(self, x: _MathOperand, *, epsilon: float) -> PySignal:
        """Smooth approximation of ``max(x, 0)``."""
        return expr("smooth_positive", x, MathNamespace._positive_epsilon(epsilon))

    def smooth_clip(
        self,
        x: _MathOperand,
        lower: _MathOperand,
        upper: _MathOperand,
        *,
        epsilon: float,
    ) -> PySignal:
        """Smooth approximation of ``clip(x, lower, upper)``."""
        return expr(
            "smooth_clip", x, lower, upper, MathNamespace._positive_epsilon(epsilon)
        )

    def regularized_divide(
        self,
        numerator: _MathOperand,
        denominator: _MathOperand,
        *,
        epsilon: float,
    ) -> PySignal:
        """Divide using ``a*b/(b**2 + epsilon**2)`` near a zero denominator."""
        return expr(
            "regularized_divide",
            numerator,
            denominator,
            MathNamespace._positive_epsilon(epsilon),
        )

    def smooth_sqrt(self, x: _MathOperand, *, epsilon: float) -> PySignal:
        """Square root of a smoothly positive radicand."""
        return expr("smooth_sqrt", x, MathNamespace._positive_epsilon(epsilon))

    def power(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        return expr("power", x, y)

    # ---- 取整 / 绝对值 ----

    def abs(self, x: _MathOperand) -> PySignal:
        return expr("abs", x)

    def sign(self, x: _MathOperand) -> PySignal:
        return expr("sign", x)

    def ceil(self, x: _MathOperand) -> PySignal:
        return expr("ceil", x)

    def floor(self, x: _MathOperand) -> PySignal:
        return expr("floor", x)

    def round(self, x: _MathOperand) -> PySignal:
        return expr("round", x)

    # ---- 比较 ----

    def max(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        return expr("max", x, y)

    def min(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        return expr("min", x, y)

    def clip(
        self, x: _MathOperand, lower: _MathOperand, upper: _MathOperand
    ) -> PySignal:
        return expr("clip", x, lower, upper)

    # ---- 线性代数 ----

    def matmul(self, a: _MathOperand, b: _MathOperand) -> PySignal:
        return expr("matmul", a, b)

    def transpose(self, x: _MathOperand) -> PySignal:
        return expr("transpose", x)

    def dot(self, a: _MathOperand, b: _MathOperand) -> PySignal:
        return expr("dot", a, b)

    def cross(self, a: _MathOperand, b: _MathOperand) -> PySignal:
        return expr("cross", a, b)

    def hadamard(self, a: _MathOperand, b: _MathOperand) -> PySignal:
        return expr("hadamard", a, b)

    def norm(self, x: _MathOperand, ord: int | float = 2) -> PySignal:
        return expr("norm", x, ord=ord)

    # ---- 线性代数 / 矩阵分解 ----
    # 注：eig, svd, pinv, lu, cholesky, qr 已删除。
    # 这些 op 在 CasADi 中或不存在 (svd, lu)、或仅 MX (pinv)、
    # 或 API 返回格式与 NumPy 不兼容 (eig, cholesky, qr)。

    def det(self, x: _MathOperand) -> PySignal:
        return expr("det", x)

    def inv(self, x: _MathOperand) -> PySignal:
        return expr("inv", x)

    def solve(self, a: _MathOperand, b: _MathOperand) -> PySignal:
        return expr("solve", a, b)

    # ---- 逻辑 ----

    def where(self, cond: _MathOperand, x: _MathOperand, y: _MathOperand) -> PySignal:
        """条件选择 cond ? x : y（等价于 if_else）。"""
        return expr("where", cond, x, y)

    def if_else(
        self, cond: _MathOperand, if_true: _MathOperand, if_false: _MathOperand
    ) -> PySignal:
        """条件选择 cond ? if_true : if_false。"""
        return expr("if_else", cond, if_true, if_false)

    def logic_and(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        return expr("logic_and", x, y)

    def logic_or(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        return expr("logic_or", x, y)

    def logic_not(self, x: _MathOperand) -> PySignal:
        return expr("logic_not", x)

    # ---- 比较 ----

    def greater_than(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        """逐元素比较 x > y，返回布尔信号。"""
        return expr("greater_than", x, y)

    def less_than(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        """逐元素比较 x < y，返回布尔信号。"""
        return expr("less_than", x, y)

    def greater_equal(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        """逐元素比较 x >= y，返回布尔信号。"""
        return expr("greater_equal", x, y)

    def less_equal(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        """逐元素比较 x <= y，返回布尔信号。"""
        return expr("less_equal", x, y)

    # ---- 归约 ----

    def sum(self, x: _MathOperand, axis: int | None = None) -> PySignal:
        return expr("sum", x, axis=axis)

    def mean(self, x: _MathOperand, axis: int | None = None) -> PySignal:
        return expr("mean", x, axis=axis)

    def prod(self, x: _MathOperand, axis: int | None = None) -> PySignal:
        return expr("prod", x, axis=axis)

    def max_reduce(self, x: _MathOperand, axis: int | None = None) -> PySignal:
        return expr("max_reduce", x, axis=axis)

    def min_reduce(self, x: _MathOperand, axis: int | None = None) -> PySignal:
        return expr("min_reduce", x, axis=axis)

    def argmax(self, x: _MathOperand, axis: int | None = None) -> PySignal:
        return expr("argmax", x, axis=axis)

    def argmin(self, x: _MathOperand, axis: int | None = None) -> PySignal:
        return expr("argmin", x, axis=axis)

    # ---- 索引操作 ----

    def get_at(self, x: _MathOperand, indices: _MathOperand) -> PySignal:
        return expr("get_at", x, indices)

    def update_at(
        self, x: _MathOperand, indices: _MathOperand, values: _MathOperand
    ) -> PySignal:
        return expr("update_at", x, indices, values)

    def add_at(
        self, x: _MathOperand, indices: _MathOperand, values: _MathOperand
    ) -> PySignal:
        return expr("add_at", x, indices, values)

    # ---- 高级 ----

    def polyval(self, coeffs: _MathOperand, x: _MathOperand) -> PySignal:
        return expr("polyval", coeffs, x)

    def stop_gradient(self, x: _MathOperand) -> PySignal:
        return expr("stop_gradient", x)

    def ste(
        self, forward_value: _MathOperand, backward_value: _MathOperand
    ) -> PySignal:
        return expr("ste", forward_value, backward_value)

    def custom_call(
        self,
        func: object,
        args: object,
        kwargs: object | None = None,
        name: str | None = None,
    ) -> PySignal:
        from ..codegen import BackendCapabilityError

        raise BackendCapabilityError(
            backend="all",
            operation="custom_call",
            path="<declaration>",
            reason="Python function objects cannot be persisted in SystemIR",
        )

    # ---- 角度转换 ----

    def radians(self, x: _MathOperand) -> PySignal:
        return expr("radians", x)

    def degrees(self, x: _MathOperand) -> PySignal:
        return expr("degrees", x)


# 单例实例
math = MathNamespace()
