"""
有界积分器 Component。

将状态导数积分得到状态更新，支持状态变量的上下限约束。
"""

import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel, Field

_NO_LIMIT = 1.0e12


def _filled(size: int, value: float) -> list[float]:
    return [value] * size


class IntegratorConfig(BaseModel):
    xdim: int = Field(1, gt=0, description="Dimension of state vector")


_DEFAULT_CONFIG = IntegratorConfig()


@fr.block
def BoundedIntegrator(cfg: IntegratorConfig = _DEFAULT_CONFIG):
    """
    有界积分器 Component。

    将状态导数积分得到状态更新，支持状态上下限约束。

    端口:
        xdot:        状态导数输入
        x:           积分状态
        x_out:       状态输出（直通状态值）
        upper_limit: 状态上限
        lower_limit: 状态下限
    """
    xdot = fr.input("xdot", (cfg.xdim,), description="State derivative")
    x = fr.state("x", (cfg.xdim,), description="State")
    upper = fr.param(
        "upper_limit",
        (cfg.xdim,),
        default=np.array(_filled(cfg.xdim, _NO_LIMIT)),
        description="Upper limits for state variables",
    )
    lower = fr.param(
        "lower_limit",
        (cfg.xdim,),
        default=np.array(_filled(cfg.xdim, -_NO_LIMIT)),
        description="Lower limits for state variables",
    )

    return fr.io(
        x_out=fr.output(x, dim=(cfg.xdim,), description="State output"),
        dynamics=fr.dynamics({x: xdot}),
        constraints=fr.constrain({x: fr.math.clip(x, lower, upper)}),
    )
