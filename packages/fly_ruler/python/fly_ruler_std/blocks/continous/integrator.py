"""有界积分器 Block。

把状态导数积分成状态，并在积分后按上下限裁剪状态取值。
"""

import numpy as np
from fly_ruler_core import api as fr
from pydantic import BaseModel, Field

_NO_LIMIT = 1.0e12


def _filled(size: int, value: float) -> list[float]:
    """按积分状态维数生成初值或上下界的逐元素列表。"""
    return [value] * size


class BoundedIntegratorConfig(BaseModel):
    """有界积分器的编译期配置。"""

    xdim: int = Field(default=1, gt=0, description="Dimension of state vector")
    """状态向量维数，必须为正整数。"""


_DEFAULT_CONFIG = BoundedIntegratorConfig()


@fr.block(config=BoundedIntegratorConfig)
def BoundedIntegrator(cfg: BoundedIntegratorConfig = _DEFAULT_CONFIG) -> None:
    """构造带状态上下限约束的有界积分器 Block。

    Args:
        cfg: 积分器配置，`xdim` 为状态向量维数。

    Note:
        输入 `xdot` 为状态导数，状态 `x` 经 `fr.dynamics` 积分，输出
        `x_out` 为状态值。参数 `upper_limit` 与 `lower_limit` 为状态
        上下限，默认分别为正、负无穷大；约束在积分后把 `x` 裁剪到区间内。

    Examples:
        ```python
        @fr.system
        def Sys():
            xdot = fr.input("xdot", (1,))
            cfg = BoundedIntegratorConfig(xdim=1)
            integrator = BoundedIntegrator("integrator", cfg)
            xdot >> integrator.xdot
            fr.export(x=integrator.x_out)
        ```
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

    fr.output("x_out", x, dim=(cfg.xdim,), description="State output")
    fr.dynamics({x: xdot})
    fr.constrain({x: fr.math.clip(x, lower, upper)})
