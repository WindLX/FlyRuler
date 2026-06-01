"""
fr.math 数学运算命名空间
=======================

通过 ``fr.math`` 访问的符号数学操作集合。

所有操作返回表达式 ``Signal``，在运行时由 ``eval_expr`` 分派到
``MathBackend`` 的对应方法。

每一类操作按 MathBackend 分组：
- 创建: vector / matrix / scalar / zeros / ones / eye / zeros_like / ones_like
- 形状: reshape / concatenate / stack / flatten /
        split / squeeze / unsqueeze / expand_dims
- 三角: sin / cos / tan / asin / acos / atan / atan2
- 双曲: sinh / cosh / tanh / asinh / acosh / atanh
- 指数/对数: exp / log / log10 / sqrt / power
- 取整: ceil / floor / round / abs / sign
- 比较: max / min / clip
- 线性代数: matmul / transpose / dot / cross / hadamard / norm
- 矩阵分解: det / inv / solve / eig / svd / pinv / lu / cholesky / qr
- 逻辑: if_else / where / logic_and / logic_or / logic_not
- 归约: sum / mean / prod / max_reduce / min_reduce / argmax / argmin
- 索引: get_at / update_at / add_at
- 高级: polyval / stop_gradient / ste / custom_call
- 角度: radians / degrees
"""

from __future__ import annotations

from typing import Any

from ...basic import Dimension
from ..ir.expr import Signal, expr


class MathNamespace:
    """
    数学运算命名空间，通过 ``fr.math`` 访问。
    """

    # ---- 创建 ----

    def vector(self, data: Any) -> Signal:
        """将 Python 一维数组转换为后端向量。"""
        return expr("vector", data)

    def matrix(self, data: Any) -> Signal:
        """将 Python 二维数组转换为后端矩阵。"""
        return expr("matrix", data)

    def scalar(self, value: float) -> Signal:
        """将 Python 浮点数转换为后端标量。"""
        return expr("scalar", value)

    def zeros(self, shape: Dimension) -> Signal:
        """创建 shape 形状的全零张量。"""
        return expr("zeros", tuple(shape), shape=shape)

    def zeros_like(self, x: Any) -> Signal:
        """创建与 x 同形状的全零张量。"""
        return expr("zeros_like", x)

    def ones(self, shape: Dimension) -> Signal:
        """创建 shape 形状的全一张量。"""
        return expr("ones", tuple(shape), shape=shape)

    def ones_like(self, x: Any) -> Signal:
        """创建与 x 同形状的全一张量。"""
        return expr("ones_like", x)

    def eye(self, n: int) -> Signal:
        """创建 n×n 单位矩阵。"""
        return expr("eye", n, shape=(n, n))

    # ---- 形状操作 ----

    def reshape(self, x: Any, shape: Dimension) -> Signal:
        """将 x 重塑为 shape 形状。"""
        return expr("reshape", x, tuple(shape), shape=shape)

    def concatenate(self, arrays: list[Any], axis: int = 0) -> Signal:
        """沿指定轴连接一组数组。"""
        return expr("concatenate", arrays, axis=axis)

    def stack(self, arrays: list[Any], axis: int = 0) -> Signal:
        """沿新轴堆叠一组数组。"""
        return expr("stack", arrays, axis=axis)

    def flatten(self, x: Any) -> Signal:
        """展平为一维数组。"""
        return expr("flatten", x)

    def split(
        self, x: Any, indices_or_sections: int | list[int], axis: int = 0
    ) -> Signal:
        """沿指定轴拆分数组。"""
        return expr("split", x, indices_or_sections, axis=axis)

    def squeeze(self, x: Any, axis: int | None = None) -> Signal:
        """删除长度为 1 的维度。"""
        return expr("squeeze", x, axis=axis)

    def unsqueeze(self, x: Any, axis: int) -> Signal:
        """在指定位置插入一个长度为 1 的维度。"""
        return expr("unsqueeze", x, axis=axis)

    def expand_dims(self, x: Any, axis: int) -> Signal:
        """在指定位置扩展一个维度。"""
        return expr("expand_dims", x, axis=axis)

    # ---- 三角函数 ----

    def sin(self, x: Any) -> Signal:
        return expr("sin", x)

    def cos(self, x: Any) -> Signal:
        return expr("cos", x)

    def tan(self, x: Any) -> Signal:
        return expr("tan", x)

    def asin(self, x: Any) -> Signal:
        return expr("asin", x)

    def acos(self, x: Any) -> Signal:
        return expr("acos", x)

    def atan(self, x: Any) -> Signal:
        return expr("atan", x)

    def atan2(self, x: Any, y: Any) -> Signal:
        return expr("atan2", x, y)

    # ---- 双曲函数 ----

    def sinh(self, x: Any) -> Signal:
        return expr("sinh", x)

    def cosh(self, x: Any) -> Signal:
        return expr("cosh", x)

    def tanh(self, x: Any) -> Signal:
        return expr("tanh", x)

    def asinh(self, x: Any) -> Signal:
        return expr("asinh", x)

    def acosh(self, x: Any) -> Signal:
        return expr("acosh", x)

    def atanh(self, x: Any) -> Signal:
        return expr("atanh", x)

    # ---- 指数 / 对数 ----

    def exp(self, x: Any) -> Signal:
        return expr("exp", x)

    def log(self, x: Any) -> Signal:
        return expr("log", x)

    def log10(self, x: Any) -> Signal:
        return expr("log10", x)

    def sqrt(self, x: Any) -> Signal:
        return expr("sqrt", x)

    def power(self, x: Any, y: Any) -> Signal:
        return expr("power", x, y)

    # ---- 取整 / 绝对值 ----

    def abs(self, x: Any) -> Signal:
        return expr("abs", x)

    def sign(self, x: Any) -> Signal:
        return expr("sign", x)

    def ceil(self, x: Any) -> Signal:
        return expr("ceil", x)

    def floor(self, x: Any) -> Signal:
        return expr("floor", x)

    def round(self, x: Any) -> Signal:
        return expr("round", x)

    # ---- 比较 ----

    def max(self, x: Any, y: Any) -> Signal:
        return expr("max", x, y)

    def min(self, x: Any, y: Any) -> Signal:
        return expr("min", x, y)

    def clip(self, x: Any, lower: Any, upper: Any) -> Signal:
        return expr("clip", x, lower, upper)

    # ---- 线性代数 ----

    def matmul(self, a: Any, b: Any) -> Signal:
        return expr("matmul", a, b)

    def transpose(self, x: Any) -> Signal:
        return expr("transpose", x)

    def dot(self, a: Any, b: Any) -> Signal:
        return expr("dot", a, b)

    def cross(self, a: Any, b: Any) -> Signal:
        return expr("cross", a, b)

    def hadamard(self, a: Any, b: Any) -> Signal:
        return expr("hadamard", a, b)

    def norm(self, x: Any, ord: int | float = 2) -> Signal:
        return expr("norm", x, ord=ord)

    # ---- 矩阵分解 ----

    def det(self, x: Any) -> Signal:
        return expr("det", x)

    def inv(self, x: Any) -> Signal:
        return expr("inv", x)

    def solve(self, a: Any, b: Any) -> Signal:
        return expr("solve", a, b)

    def eig(self, x: Any) -> Signal:
        return expr("eig", x)

    def svd(self, x: Any) -> Signal:
        return expr("svd", x)

    def pinv(self, x: Any) -> Signal:
        return expr("pinv", x)

    def lu(self, x: Any) -> Signal:
        return expr("lu", x)

    def cholesky(self, x: Any) -> Signal:
        return expr("cholesky", x)

    def qr(self, x: Any) -> Signal:
        return expr("qr", x)

    # ---- 逻辑 ----

    def where(self, cond: Any, x: Any, y: Any) -> Signal:
        """条件选择 cond ? x : y（等价于 if_else）。"""
        return expr("where", cond, x, y)

    def if_else(self, cond: Any, if_true: Any, if_false: Any) -> Signal:
        """条件选择 cond ? if_true : if_false。"""
        return expr("if_else", cond, if_true, if_false)

    def logic_and(self, x: Any, y: Any) -> Signal:
        return expr("logic_and", x, y)

    def logic_or(self, x: Any, y: Any) -> Signal:
        return expr("logic_or", x, y)

    def logic_not(self, x: Any) -> Signal:
        return expr("logic_not", x)

    # ---- 归约 ----

    def sum(self, x: Any, axis: int | None = None) -> Signal:
        return expr("sum", x, axis=axis)

    def mean(self, x: Any, axis: int | None = None) -> Signal:
        return expr("mean", x, axis=axis)

    def prod(self, x: Any, axis: int | None = None) -> Signal:
        return expr("prod", x, axis=axis)

    def max_reduce(self, x: Any, axis: int | None = None) -> Signal:
        return expr("max_reduce", x, axis=axis)

    def min_reduce(self, x: Any, axis: int | None = None) -> Signal:
        return expr("min_reduce", x, axis=axis)

    def argmax(self, x: Any, axis: int | None = None) -> Signal:
        return expr("argmax", x, axis=axis)

    def argmin(self, x: Any, axis: int | None = None) -> Signal:
        return expr("argmin", x, axis=axis)

    # ---- 索引操作 ----

    def get_at(self, x: Any, indices: Any) -> Signal:
        return expr("get_at", x, indices)

    def update_at(self, x: Any, indices: Any, values: Any) -> Signal:
        return expr("update_at", x, indices, values)

    def add_at(self, x: Any, indices: Any, values: Any) -> Signal:
        return expr("add_at", x, indices, values)

    # ---- 高级 ----

    def polyval(self, coeffs: Any, x: Any) -> Signal:
        return expr("polyval", coeffs, x)

    def stop_gradient(self, x: Any) -> Signal:
        return expr("stop_gradient", x)

    def ste(self, forward_value: Any, backward_value: Any) -> Signal:
        return expr("ste", forward_value, backward_value)

    def custom_call(
        self, func: Any, args: Any, kwargs: Any = None, name: str | None = None
    ) -> Signal:
        return expr("custom_call", func, args, kwargs=kwargs, name=name)

    # ---- 角度转换 ----

    def radians(self, x: Any) -> Signal:
        return expr("radians", x)

    def degrees(self, x: Any) -> Signal:
        return expr("degrees", x)


# 单例实例
math = MathNamespace()
