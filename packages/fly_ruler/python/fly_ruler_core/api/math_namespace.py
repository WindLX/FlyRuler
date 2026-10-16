"""`fr.math` 数学运算命名空间。

通过 `fr.math` 访问的符号数学操作集合。所有操作接受 `PySignal` 或
Python 字面量（int / float / list / ndarray），返回表达式 `PySignal`，
在 CodeGen 阶段 lower 为对应后端的 Python 源码（`np.*` / `ca.*` /
`jnp.*`）。

操作按用途分组：创建、形状、三角、双曲、指数与对数、正则化、取整、
比较、线性代数、矩阵分解、逻辑、归约、索引、高阶函数与角度转换。
"""

from __future__ import annotations

import json
import warnings
from collections.abc import Sequence
from math import isfinite

import numpy as np
from numpy.typing import ArrayLike

from .._core import PySignal, expr, operator_call
from ..basic import Dimension
from ..ops import OperatorDefinition, _call_schema
from ..payloads import DEFAULT_EXTERNALIZE_THRESHOLD
from .shape import as_signal, normalize_dim
from .sparse import SparsePattern

# -- 数学运算可接受的运算数类型 --------------------------
# 多数数学运算接受 PySignal（用于惰性符号追踪）或普通 Python
# 字面量（int / float / list / tuple / ndarray），后者在
# FFI 边界处被强制转换。
type _MathOperand = PySignal | ArrayLike
# `numpy.typing.ArrayLike` 有意排除嵌套在 Python 容器内的符号
# `PySignal` 对象。`vector` 与 `matrix` 又是动态符号数组的
# 公开构造器，因此它们的边界必须接受 `[signal[0], signal[1]]`
# 这类序列以及嵌套的矩阵行。
# `Sequence[object]` 是协变的，而 `list[object]` 不是，
# 因此它既能描述这些容器，又不削弱 math API 其余部分的约束。
type _ArrayConstructorInput = ArrayLike | Sequence[object]


class _MathNamespace:
    """数学运算命名空间，通过 `fr.math` 访问。

    方法在构图阶段生成 lazy 表达式，不立即求值；具体数值语义由各后端
    CodeGen 决定。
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

    def sparse_matvec(
        self,
        values: _MathOperand,
        x: _MathOperand,
        *,
        pattern: SparsePattern,
    ) -> PySignal:
        """计算静态 CSR 模式、动态系数的矩阵向量乘积。

        Args:
            values: 长度 pattern.nnz 的动态系数，按 CSR 行序排列。
            x: 长度 pattern.shape[1] 的动态向量。
            pattern: ``fr.resource.sparse_pattern`` 声明的静态索引。

        Returns:
            长度 pattern.shape[0] 的向量；空行的结果为零。

        Note:
            值为每行 ``sum(values[e] * x[columns[e]])``。
            JAX/CasADi/Torch 对 values 和 x 均保留高阶 AD；若 values 来自
            插值，查询坐标的导数继续传播。NumPy 提供同一数值计算。
        """
        return expr(
            "sparse_matvec",
            values,
            x,
            resource=pattern.resource,
            n_rows=pattern.shape[0],
            n_cols=pattern.shape[1],
            nnz=pattern.nnz,
        )

    # ---- 创建 ----

    def vector(self, data: _ArrayConstructorInput) -> PySignal:
        """把 Python 一维数组转换为后端向量信号。

        Args:
            data: 一维数组或符号信号序列。

        Returns:
            PySignal: 计算结果信号。
        """
        _MathNamespace._warn_large_literal(data, op="fr.math.vector")
        return expr("vector", data)

    def matrix(self, data: _ArrayConstructorInput) -> PySignal:
        """把 Python 二维数组转换为后端矩阵信号。

        Args:
            data: 二维数组或按行组织的符号信号序列。

        Returns:
            PySignal: 计算结果信号。
        """
        _MathNamespace._warn_large_literal(data, op="fr.math.matrix")
        return expr("matrix", data)

    def scalar(self, value: float) -> PySignal:
        """把 Python 浮点数转换为后端标量信号。

        Args:
            value: 标量数值。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("scalar", value)

    def zeros(self, shape: Dimension) -> PySignal:
        """创建指定形状的全零张量信号。

        Args:
            shape: 张量形状，单 int 或 int 的 list/tuple。

        Returns:
            PySignal: 计算结果信号。
        """
        dim = normalize_dim(shape)
        return expr("zeros", dim, shape=dim)

    def zeros_like(self, x: _MathOperand) -> PySignal:
        """创建与输入同形状的全零张量信号。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("zeros_like", x)

    def ones(self, shape: Dimension) -> PySignal:
        """创建指定形状的全一张量信号。

        Args:
            shape: 张量形状，单 int 或 int 的 list/tuple。

        Returns:
            PySignal: 计算结果信号。
        """
        dim = normalize_dim(shape)
        return expr("ones", dim, shape=dim)

    def ones_like(self, x: _MathOperand) -> PySignal:
        """创建与输入同形状的全一张量信号。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("ones_like", x)

    def eye(self, n: int) -> PySignal:
        """创建 n×n 单位矩阵信号。

        Args:
            n: 矩阵阶数，必须为正整数。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("eye", n, shape=(n, n))

    # ---- 形状操作 ----

    def reshape(self, x: _MathOperand, shape: Dimension) -> PySignal:
        """把输入重塑为指定形状。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            shape: 目标形状，单 int 或 int 的 list/tuple。

        Returns:
            PySignal: 计算结果信号。
        """
        dim = normalize_dim(shape)
        return expr("reshape", x, dim, shape=dim)

    def concatenate(self, arrays: list[_MathOperand], axis: int = 0) -> PySignal:
        """沿已有轴连接一组数组。

        Args:
            arrays: 待连接的数组序列。
            axis: 连接轴，默认 0。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("concatenate", arrays, axis=axis)

    def stack(self, arrays: list[_MathOperand], axis: int = 0) -> PySignal:
        """沿新轴堆叠一组数组。

        Args:
            arrays: 待堆叠的数组序列。
            axis: 新轴位置，默认 0。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("stack", arrays, axis=axis)

    def flatten(self, x: _MathOperand) -> PySignal:
        """把输入展平为一维数组。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("flatten", x)

    def split(
        self, x: _MathOperand, indices_or_sections: int | list[int], axis: int = 0
    ) -> tuple[PySignal, ...]:
        """沿静态边界把向量或矩阵拆成多个信号。

        Args:
            x: 待拆分的向量或矩阵操作数。
            indices_or_sections: 分片数或分界索引列表。
            axis: 拆分轴，默认 0。

        Returns:
            tuple[PySignal, ...]: 拆分得到的信号元组。

        Raises:
            ValueError: 存储秩不是一维或二维、分片无法整除或轴越界时抛出。
            TypeError: 轴、分片数或分界索引类型不合法时抛出。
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
            # NumPy 把显式索引当作切片终点：负值相对轴末端解释，
            # 且所有取值都会被裁剪。边界刻意允许非单调，
            # 因此逆向区间会得到空切片，
            # 而不是被静默重排。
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
        """删除长度为 1 的维度。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            axis: 要删除的轴；省略时删除所有长度为 1 的轴，默认 `None`。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("squeeze", x, axis=axis)

    def unsqueeze(self, x: _MathOperand, axis: int) -> PySignal:
        """在指定位置插入一个长度为 1 的维度。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            axis: 插入位置。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("unsqueeze", x, axis=axis)

    def expand_dims(self, x: _MathOperand, axis: int) -> PySignal:
        """在指定位置扩展一个维度。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            axis: 扩展位置。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("expand_dims", x, axis=axis)

    # ---- 三角函数 ----

    def sin(self, x: _MathOperand) -> PySignal:
        """计算逐元素正弦。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("sin", x)

    def cos(self, x: _MathOperand) -> PySignal:
        """计算逐元素余弦。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("cos", x)

    def tan(self, x: _MathOperand) -> PySignal:
        """计算逐元素正切。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("tan", x)

    def asin(self, x: _MathOperand) -> PySignal:
        """计算逐元素反正弦。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("asin", x)

    def acos(self, x: _MathOperand) -> PySignal:
        """计算逐元素反余弦。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("acos", x)

    def atan(self, x: _MathOperand) -> PySignal:
        """计算逐元素反正切。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("atan", x)

    def atan2(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        """计算逐元素两参数反正切 `atan2(x, y)`。

        首参是纵坐标、次参是横坐标，与标准 atan2 的参数顺序一致。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            y: 第二个操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("atan2", x, y)

    # ---- 双曲函数 ----

    def sinh(self, x: _MathOperand) -> PySignal:
        """计算逐元素双曲正弦。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("sinh", x)

    def cosh(self, x: _MathOperand) -> PySignal:
        """计算逐元素双曲余弦。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("cosh", x)

    def tanh(self, x: _MathOperand) -> PySignal:
        """计算逐元素双曲正切。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("tanh", x)

    def asinh(self, x: _MathOperand) -> PySignal:
        """计算逐元素反双曲正弦。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("asinh", x)

    def acosh(self, x: _MathOperand) -> PySignal:
        """计算逐元素反双曲余弦。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("acosh", x)

    def atanh(self, x: _MathOperand) -> PySignal:
        """计算逐元素反双曲正切。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("atanh", x)

    # ---- 指数 / 对数 ----

    def exp(self, x: _MathOperand) -> PySignal:
        """计算逐元素自然指数。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("exp", x)

    def log(self, x: _MathOperand) -> PySignal:
        """计算逐元素自然对数。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("log", x)

    def log10(self, x: _MathOperand) -> PySignal:
        """计算逐元素常用对数。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("log10", x)

    def sqrt(self, x: _MathOperand) -> PySignal:
        """计算逐元素平方根。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("sqrt", x)

    def smooth_abs(self, x: _MathOperand, *, epsilon: float) -> PySignal:
        """计算光滑近似的绝对值。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            epsilon: 正则化尺度，必须为正的有限数。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("smooth_abs", x, _MathNamespace._positive_epsilon(epsilon))

    def smooth_norm(self, x: _MathOperand, *, epsilon: float) -> PySignal:
        """计算光滑近似的欧几里得范数。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            epsilon: 正则化尺度，必须为正的有限数。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("smooth_norm", x, _MathNamespace._positive_epsilon(epsilon))

    def smooth_positive(self, x: _MathOperand, *, epsilon: float) -> PySignal:
        """计算光滑近似的 `max(x, 0)`。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            epsilon: 正则化尺度，必须为正的有限数。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("smooth_positive", x, _MathNamespace._positive_epsilon(epsilon))

    def smooth_clip(
        self,
        x: _MathOperand,
        lower: _MathOperand,
        upper: _MathOperand,
        *,
        epsilon: float,
    ) -> PySignal:
        """计算光滑近似的区间截断。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            lower: 下界。
            upper: 上界。
            epsilon: 正则化尺度，必须为正的有限数。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr(
            "smooth_clip", x, lower, upper, _MathNamespace._positive_epsilon(epsilon)
        )

    def regularized_divide(
        self,
        numerator: _MathOperand,
        denominator: _MathOperand,
        *,
        epsilon: float,
    ) -> PySignal:
        """在分母接近零时使用正则化除法。

        Args:
            numerator: 分子。
            denominator: 分母。
            epsilon: 正则化尺度，必须为正的有限数。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr(
            "regularized_divide",
            numerator,
            denominator,
            _MathNamespace._positive_epsilon(epsilon),
        )

    def smooth_sqrt(self, x: _MathOperand, *, epsilon: float) -> PySignal:
        """计算被开方数经光滑正化后的平方根。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            epsilon: 正则化尺度，必须为正的有限数。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("smooth_sqrt", x, _MathNamespace._positive_epsilon(epsilon))

    def power(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        """计算逐元素幂。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            y: 第二个操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("power", x, y)

    # ---- 取整 / 绝对值 ----

    def abs(self, x: _MathOperand) -> PySignal:
        """计算逐元素绝对值。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("abs", x)

    def sign(self, x: _MathOperand) -> PySignal:
        """计算逐元素符号。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("sign", x)

    def ceil(self, x: _MathOperand) -> PySignal:
        """计算逐元素向上取整。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("ceil", x)

    def floor(self, x: _MathOperand) -> PySignal:
        """计算逐元素向下取整。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("floor", x)

    def round(self, x: _MathOperand) -> PySignal:
        """计算逐元素最近整数舍入，半整数取偶数；CasADi 不支持。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("round", x)

    # ---- 比较 ----

    def max(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        """计算逐元素较大值。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            y: 第二个操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("max", x, y)

    def min(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        """计算逐元素较小值。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            y: 第二个操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("min", x, y)

    def clip(
        self, x: _MathOperand, lower: _MathOperand, upper: _MathOperand
    ) -> PySignal:
        """把逐元素取值截断到 `[lower, upper]`。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            lower: 下界。
            upper: 上界。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("clip", x, lower, upper)

    # ---- 线性代数 ----

    def matmul(self, a: _MathOperand, b: _MathOperand) -> PySignal:
        """计算矩阵乘法。

        Args:
            a: 左操作数，`PySignal` 或 Python 字面量。
            b: 右操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("matmul", a, b)

    def transpose(self, x: _MathOperand) -> PySignal:
        """计算矩阵转置。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("transpose", x)

    def dot(self, a: _MathOperand, b: _MathOperand) -> PySignal:
        """计算向量点积。

        Args:
            a: 左操作数，`PySignal` 或 Python 字面量。
            b: 右操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("dot", a, b)

    def cross(self, a: _MathOperand, b: _MathOperand) -> PySignal:
        """计算三维向量叉积。

        Args:
            a: 左操作数，`PySignal` 或 Python 字面量。
            b: 右操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("cross", a, b)

    def hadamard(self, a: _MathOperand, b: _MathOperand) -> PySignal:
        """计算逐元素乘积。

        Args:
            a: 左操作数，`PySignal` 或 Python 字面量。
            b: 右操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("hadamard", a, b)

    def norm(self, x: _MathOperand, ord: float = 2) -> PySignal:
        """计算向量范数。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            ord: 范数阶数，默认 2。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("norm", x, ord=ord)

    # ---- 线性代数 / 矩阵分解 ----
    # 注：eig, svd, pinv, lu, cholesky, qr 已删除。
    # 这些 op 在 CasADi 中或不存在 (svd, lu)、或仅 MX (pinv)、
    # 或 API 返回格式与 NumPy 不兼容 (eig, cholesky, qr)。

    def det(self, x: _MathOperand) -> PySignal:
        """计算矩阵行列式。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("det", x)

    def inv(self, x: _MathOperand) -> PySignal:
        """计算矩阵逆。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("inv", x)

    def solve(self, a: _MathOperand, b: _MathOperand) -> PySignal:
        """求解线性方程组 `a @ x = b`。

        Args:
            a: 左操作数，`PySignal` 或 Python 字面量。
            b: 右操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("solve", a, b)

    # ---- 逻辑 ----

    def where(self, cond: _MathOperand, x: _MathOperand, y: _MathOperand) -> PySignal:
        """按条件在两个操作数间逐元素选择。

        Args:
            cond: 条件操作数。
            x: 输入操作数，`PySignal` 或 Python 字面量。
            y: 第二个操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("where", cond, x, y)

    def if_else(
        self, cond: _MathOperand, if_true: _MathOperand, if_false: _MathOperand
    ) -> PySignal:
        """按条件在真值与假值间逐元素选择。

        Args:
            cond: 条件操作数。
            if_true: 条件成立时的取值。
            if_false: 条件不成立时的取值。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("if_else", cond, if_true, if_false)

    def logic_and(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        """计算逐元素逻辑与。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            y: 第二个操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("logic_and", x, y)

    def logic_or(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        """计算逐元素逻辑或。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            y: 第二个操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("logic_or", x, y)

    def logic_not(self, x: _MathOperand) -> PySignal:
        """计算逐元素逻辑非。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("logic_not", x)

    # ---- 比较 ----

    def greater_than(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        """逐元素比较 `x > y`，返回布尔信号。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            y: 第二个操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 布尔结果信号。
        """
        return expr("greater_than", x, y)

    def less_than(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        """逐元素比较 `x < y`，返回布尔信号。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            y: 第二个操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 布尔结果信号。
        """
        return expr("less_than", x, y)

    def greater_equal(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        """逐元素比较 `x >= y`，返回布尔信号。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            y: 第二个操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 布尔结果信号。
        """
        return expr("greater_equal", x, y)

    def less_equal(self, x: _MathOperand, y: _MathOperand) -> PySignal:
        """逐元素比较 `x <= y`，返回布尔信号。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            y: 第二个操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 布尔结果信号。
        """
        return expr("less_equal", x, y)

    # ---- 归约 ----

    def sum(self, x: _MathOperand, axis: int | None = None) -> PySignal:
        """沿轴求和。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            axis: 归约轴；省略时对所有元素归约，默认 `None`。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("sum", x, axis=axis)

    def mean(self, x: _MathOperand, axis: int | None = None) -> PySignal:
        """沿轴求平均。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            axis: 归约轴；省略时对所有元素归约，默认 `None`。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("mean", x, axis=axis)

    def prod(self, x: _MathOperand, axis: int | None = None) -> PySignal:
        """沿轴求乘积。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            axis: 归约轴；省略时对所有元素归约，默认 `None`。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("prod", x, axis=axis)

    def max_reduce(self, x: _MathOperand, axis: int | None = None) -> PySignal:
        """沿轴求最大值。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            axis: 归约轴；省略时对所有元素归约，默认 `None`。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("max_reduce", x, axis=axis)

    def min_reduce(self, x: _MathOperand, axis: int | None = None) -> PySignal:
        """沿轴求最小值。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            axis: 归约轴；省略时对所有元素归约，默认 `None`。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("min_reduce", x, axis=axis)

    def argmax(self, x: _MathOperand, axis: int | None = None) -> PySignal:
        """沿轴求最大值索引。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            axis: 归约轴；省略时对所有元素归约，默认 `None`。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("argmax", x, axis=axis)

    def argmin(self, x: _MathOperand, axis: int | None = None) -> PySignal:
        """沿轴求最小值索引。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            axis: 归约轴；省略时对所有元素归约，默认 `None`。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("argmin", x, axis=axis)

    # ---- 索引操作 ----

    def get_at(self, x: _MathOperand, indices: _MathOperand) -> PySignal:
        """按索引从输入中取值。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            indices: 索引操作数。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("get_at", x, indices)

    def update_at(
        self, x: _MathOperand, indices: _MathOperand, values: _MathOperand
    ) -> PySignal:
        """按索引把值写入输入的副本。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            indices: 索引操作数。
            values: 待写入的值。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("update_at", x, indices, values)

    def add_at(
        self, x: _MathOperand, indices: _MathOperand, values: _MathOperand
    ) -> PySignal:
        """按索引把值累加到输入的副本。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。
            indices: 索引操作数。
            values: 待累加的值。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("add_at", x, indices, values)

    # ---- 高级 ----

    def polyval(self, coeffs: _MathOperand, x: _MathOperand) -> PySignal:
        """按系数序列计算多项式取值。

        Args:
            coeffs: 多项式系数，按最高次到常数项排列。
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("polyval", coeffs, x)

    def stop_gradient(self, x: _MathOperand) -> PySignal:
        """保留输入数值，阻断经过该节点的自动微分；CasADi 不支持。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("stop_gradient", x)

    def ste(
        self, forward_value: _MathOperand, backward_value: _MathOperand
    ) -> PySignal:
        """构造前向取真值、反向取梯度的直通估计。

        Args:
            forward_value: 前向取值。
            backward_value: 反向梯度取值。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("ste", forward_value, backward_value)

    def call(
        self,
        definition: OperatorDefinition,
        *inputs: _MathOperand,
        **attributes: object,
    ) -> PySignal:
        """声明显式注册的用户纯函数算子调用。

        Args:
            definition: 稳定且已注册的数学定义。
            inputs: 按定义顺序连接的可求导 Tensor 输入。
            attributes: 经 schema 校验的静态属性；不参与求导。

        Returns:
            单个输出信号，形状和类型由定义决定。

        Raises:
            ValueError: 提供者缺失、属性非法或输入元数据不匹配。
            TypeError: definition 不是 OperatorDefinition，或静态属性值不支持。
        """
        if not isinstance(definition, OperatorDefinition):
            raise TypeError("call requires a registered OperatorDefinition")
        specification = _call_schema(definition, attributes)
        return operator_call(
            json.dumps(specification, sort_keys=True, allow_nan=False), *inputs
        )

    # ---- 角度转换 ----

    def radians(self, x: _MathOperand) -> PySignal:
        """把角度转换为弧度。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("radians", x)

    def degrees(self, x: _MathOperand) -> PySignal:
        """把弧度转换为角度。

        Args:
            x: 输入操作数，`PySignal` 或 Python 字面量。

        Returns:
            PySignal: 计算结果信号。
        """
        return expr("degrees", x)


# 单例实例
math = _MathNamespace()
"""`fr.math` 暴露的数学运算命名空间单例。"""
