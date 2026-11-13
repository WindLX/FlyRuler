"""零极点形式 Block。

先把零极点形式展开为传递函数系数，再以可控规范型实现，形式为
`H(s) = k * prod(s - zi) / prod(s - pj)`。
"""

import numpy as np
from fly_ruler_core import api as fr
from pydantic import BaseModel, Field

from fly_ruler_std.libs.linear_system import controllable_canonical_form


class ZeroPoleConfig(BaseModel):
    """零极点形式的编译期配置。"""

    zeros: list[complex] = Field(default_factory=list, description="Zero locations")
    """零点位置列表，可为空表示没有零点。"""
    poles: list[complex] = Field(default_factory=list, description="Pole locations")
    """极点位置列表，长度决定状态向量维数。"""
    gain: float = Field(default=1.0, description="System gain")
    """系统增益 `k`，默认 1.0。"""


_DEFAULT_CONFIG = ZeroPoleConfig()


@fr.block(config=ZeroPoleConfig)
def ZeroPole(cfg: ZeroPoleConfig = _DEFAULT_CONFIG) -> None:
    """展开零极点形式后构造传递函数 Block。

    Args:
        cfg: 零极点配置，`zeros`、`poles` 为复零点、复极点，`gain` 为增益。

    Note:
        传递函数为 `H(s) = k * prod(s - zi) / prod(s - pj)`，系数经
        `controllable_canonical_form` 转成状态空间实现。输入 `u` 与
        输出 `y` 为标量，状态 `x` 维数为 `len(poles)`。

    Examples:
        ```python
        @fr.system
        def Sys():
            u = fr.input("u", (1,))
            cfg = ZeroPoleConfig(poles=[-1.0], gain=2.0)
            zero_pole = ZeroPole("zero_pole", cfg)
            u >> zero_pole.u
            fr.export(y=zero_pole.y)
        ```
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

    fr.output("y", y, dim=(1,), description="Output signal")
    fr.dynamics({x: dx})
