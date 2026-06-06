"""
零极点 Component。

将零极点形式转换为传递函数系数，再以可控规范型实现。
H(s) = k * ((s-z1)(s-z2)...(s-zm)) / ((s-p1)(s-p2)...(s-pn))
"""

import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel, Field

from ...libs.linear_system import controllable_canonical_form


class ZeroPoleConfig(BaseModel):
    zeros: list[complex] = Field(default_factory=list, description="Zero locations")
    poles: list[complex] = Field(default_factory=list, description="Pole locations")
    gain: float = Field(1.0, description="System gain")


_DEFAULT_CONFIG = ZeroPoleConfig()


@fr.block
def ZeroPole(cfg: ZeroPoleConfig = _DEFAULT_CONFIG):
    """
    零极点形式 Component。

    H(s) = k * Pi(s - zi) / Pi(s - pi)

    端口:
        u: 输入信号
        y: 输出信号
        x: 状态向量 (n 维, n = len(poles))
    """
    n = len(cfg.poles)
    num_poly = np.real(np.poly(cfg.zeros)) * cfg.gain
    den_poly = np.real(np.poly(cfg.poles))
    A_np, B_np, C_np, D_np = controllable_canonical_form(num_poly, den_poly)

    u = fr.input("u", (1,), description="Input signal")
    x = fr.state("x", (n,), description="State vector")
    A = fr.param("A", (n, n), default=np.array(A_np), description="State matrix A")
    B = fr.param("B", (n, 1), default=np.array(B_np), description="Input matrix B")
    C = fr.param("C", (1, n), default=np.array(C_np), description="Output matrix C")
    D = fr.param("D", (1, 1), default=np.array(D_np), description="Feedthrough D")

    y = C @ x + D @ u
    dx = A @ x + B @ u

    return fr.io(
        y=fr.output(y, dim=(1,), description="Output signal"),
        dynamics=fr.dynamics({x: dx}),
    )
