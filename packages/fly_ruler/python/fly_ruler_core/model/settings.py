"""随模型保存的数值语义。"""

from __future__ import annotations

import math
from dataclasses import dataclass

from fly_ruler_core.model.types import SO3Integrator


@dataclass(frozen=True)
class ModelSettings:
    """模型的数值语义；与后端、缓存和输出位置无关。"""

    dt: float = 0.01
    """离散化步长，单位秒，必须有限且大于零。"""
    integrator: str = "euler"
    """连续状态积分方法名称。"""
    so3_integrator: SO3Integrator = "rkmk"
    """SO(3)状态推进方式。"""

    def __post_init__(self) -> None:
        if (
            not isinstance(self.dt, int | float)
            or isinstance(self.dt, bool)
            or not math.isfinite(self.dt)
            or self.dt <= 0
        ):
            raise ValueError("ModelSettings.dt must be finite and positive")
        if not isinstance(self.integrator, str) or not self.integrator:
            raise ValueError("ModelSettings.integrator must be a nonempty name")
        if self.so3_integrator not in ("rkmk", "projected"):
            raise ValueError(
                "ModelSettings.so3_integrator must be 'rkmk' or 'projected'"
            )


__all__ = ["ModelSettings"]
