"""
数值微分 Component。

通过一阶高通滤波器实现近似微分：G(s) = s / (tau*s + 1)
其中 tau 为滤波时间常数，值越小微分越精确但噪声放大越严重。
"""

import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel, Field


class DerivativeConfig(BaseModel):
    xdim: int = Field(1, gt=0, description="Signal dimension")
    tau: float = Field(
        1e-5, gt=0, description="Filter time constant (smaller = sharper derivative)"
    )


_DEFAULT_CONFIG = DerivativeConfig()


@fr.block
def Derivative(cfg: DerivativeConfig = _DEFAULT_CONFIG):
    """
    数值微分 Component。

    含一阶低通滤波，避免纯微分的噪声放大问题。
    传递函数：G(s) = s / (tau*s + 1)

    端口:
        u:  输入信号
        dy: 滤波后的微分信号
        x:  滤波器内部状态
        tau: 时间常数参数
    """
    u = fr.input("u", (cfg.xdim,), description="Input signal")
    x = fr.state("x", (cfg.xdim,), description="Filter internal state")
    tau = fr.param(
        "tau", (1,), default=np.array([cfg.tau]), description="Time constant"
    )
    dx = (u - x) / tau
    return fr.io(
        dy=fr.output(dx, dim=(cfg.xdim,), description="Filtered derivative"),
        dynamics=fr.dynamics({x: dx}),
    )
