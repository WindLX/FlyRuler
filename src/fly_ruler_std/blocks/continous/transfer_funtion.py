"""
传递函数 Component。

以可控规范型（controllable canonical form）将 SISO 传递函数
实现为连续状态空间模型。

H(s) = (b0*s^n + b1*s^{n-1} + ... + bn) / (s^n + a1*s^{n-1} + ... + an)
"""

import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel, Field

from ...libs.linear_system import controllable_canonical_form


class TransferFunctionConfig(BaseModel):
    num: list[float] = Field(
        ..., min_length=1, description="Numerator coefficients [b0, b1, ..., bn]"
    )
    den: list[float] = Field(
        ..., min_length=2, description="Denominator coefficients [1, a1, ..., an]"
    )


_DEFAULT_CONFIG = TransferFunctionConfig(num=[0.0, 1.0], den=[1.0, 1.0])


@fr.block
def TransferFunction(cfg: TransferFunctionConfig = _DEFAULT_CONFIG):
    """
    SISO 传递函数 Component。

    H(s) = (b0 s^n + b1 s^{n-1} + ... + bn) / (s^n + a1 s^{n-1} + ... + an)

    端口:
        u: 输入信号
        y: 输出信号
        x: 状态向量 (n 维)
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

    return fr.io(
        y=fr.output(y, dim=(1,), description="Output signal"),
        dynamics=fr.dynamics({x: dx}),
    )
