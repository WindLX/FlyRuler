"""SISO 传递函数 Block。

以可控规范型把传递函数实现为连续状态空间模型，形式为
`H(s) = (b0 s^n + ... + bn) / (s^n + a1 s^{n-1} + ... + an)`。
"""

import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel, Field

from ...libs.linear_system import controllable_canonical_form


class TransferFunctionConfig(BaseModel):
    """SISO 传递函数的编译期配置。"""

    num: list[float] = Field(
        ..., min_length=1, description="Numerator coefficients [b0, b1, ..., bn]"
    )
    """分子系数 `[b0, b1, ..., bn]`，至少一个元素，首项对应最高次。"""
    den: list[float] = Field(
        ..., min_length=2, description="Denominator coefficients [1, a1, ..., an]"
    )
    """分母系数 `[1, a1, ..., an]`，至少两个元素，首项约定为 1。"""


_DEFAULT_CONFIG = TransferFunctionConfig(num=[0.0, 1.0], den=[1.0, 1.0])


@fr.block
def TransferFunction(cfg: TransferFunctionConfig = _DEFAULT_CONFIG):
    """按可控规范型构造 SISO 传递函数 Block。

    Args:
        cfg: 传递函数配置，`num` 与 `den` 为分子、分母系数。

    Note:
        `H(s) = num(s) / den(s)`，经 `controllable_canonical_form` 转成
        状态空间实现。输入 `u` 与输出 `y` 为标量，状态 `x` 维数为
        `len(den) - 1`，参数 `A`、`B`、`C`、`D` 为实现矩阵。

    Examples:
        ```python
        @fr.system
        def Sys():
            u = fr.input("u", (1,))
            cfg = TransferFunctionConfig(num=[0.0, 1.0], den=[1.0, 1.0])
            transfer = TransferFunction(cfg, name="transfer")
            u >> transfer.u
            fr.export(y=transfer.y)
        ```
    """
    n = len(cfg.den) - 1
    A_np, B_np, C_np, D_np = controllable_canonical_form(cfg.num, cfg.den)

    u = fr.input("u", (1,), description="Input signal")
    x = fr.state("x", (n,), description="State vector")
    A = fr.param("A", (n, n), default=np.array(A_np), description="A matrix")
    B = fr.param("B", (n, 1), default=np.array(B_np), description="B matrix")
    C = fr.param("C", (1, n), default=np.array(C_np), description="C matrix")
    D = fr.param("D", (1, 1), default=np.array(D_np), description="D matrix")

    y = C @ x + D @ u
    dx = A @ x + B @ u

    fr.output("y", y, dim=(1,), description="Output signal")
    fr.dynamics({x: dx})


__all__ = [
    "TransferFunctionConfig",
    "TransferFunction",
]
