"""数值微分 Block。

通过一阶高通滤波器近似微分，传递函数为 `G(s) = s / (tau * s + 1)`。
`tau` 为滤波时间常数，越小微分越精确，但噪声放大越严重。
"""

import numpy as np
from fly_ruler_core import api as fr
from pydantic import BaseModel, Field


class DerivativeConfig(BaseModel):
    """数值微分的编译期配置。"""

    xdim: int = Field(default=1, gt=0, description="Signal dimension")
    """信号维数，必须为正整数。"""
    tau: float = Field(
        default=1e-5,
        gt=0,
        description="Filter time constant (smaller = sharper derivative)",
    )
    """滤波时间常数，必须为正数，越小微分越精确。"""


_DEFAULT_CONFIG = DerivativeConfig()


@fr.block(config=DerivativeConfig)
def Derivative(cfg: DerivativeConfig = _DEFAULT_CONFIG) -> None:
    """构造带一阶低通滤波的数值微分 Block。

    Args:
        cfg: 微分配置，`xdim` 为信号维数，`tau` 为滤波时间常数。

    Note:
        传递函数为 `G(s) = s / (tau * s + 1)`。输入 `u` 为待微分信号，
        状态 `x` 为滤波器内部状态，输出 `dy` 为滤波后的微分值，参数
        `tau` 为时间常数。

    Examples:
        ```python
        @fr.system
        def Sys():
            u = fr.input("u", (1,))
            derivative = Derivative("derivative", DerivativeConfig(xdim=1))
            u >> derivative.u
            fr.export(dy=derivative.dy)
        ```
    """
    u = fr.input("u", (cfg.xdim,), description="Input signal")
    x = fr.state("x", (cfg.xdim,), description="Filter internal state")
    tau = fr.param(
        "tau", (1,), default=np.array([cfg.tau]), description="Time constant"
    )
    dx = (u - x) / tau

    fr.output("dy", dx, dim=(cfg.xdim,), description="Filtered derivative")
    fr.dynamics({x: dx})
