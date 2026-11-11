"""最小连续推进 Block。"""

from __future__ import annotations

from fly_ruler_core import api as fr
from pydantic import BaseModel, Field


class PropulsionConfig(BaseModel):
    """以 SI 单位表达的一阶推力响应参数。"""

    max_thrust_n: float = Field(default=20.0, ge=0.0)
    time_constant_s: float = Field(default=0.1, gt=0.0)


@fr.block(config=PropulsionConfig)
def Propulsion(cfg: PropulsionConfig) -> None:
    """把归一化油门命令变成具有一阶响应的 BODY 推力。"""

    throttle = fr.input("throttle", (1,), description="归一化油门命令 [0, 1]")
    thrust_fraction = fr.state("thrust_fraction", (1,), description="实际油门量")
    command = fr.math.clip(throttle, 0.0, 1.0)
    force_body = fr.math.vector([thrust_fraction[0] * cfg.max_thrust_n, 0.0, 0.0])

    fr.output("force_body", force_body, dim=(3,), description="BODY 推进力 (N)")
    fr.dynamics({thrust_fraction: (command - thrust_fraction) / cfg.time_constant_s})
    fr.constrain({thrust_fraction: fr.math.clip(thrust_fraction, 0.0, 1.0)})
