"""标称惯量与共享质量参数；刚体和重力消费同一份物理量。"""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.physics import RigidBody6DOFConfig
from pydantic import BaseModel, ConfigDict, Field, model_validator

__all__ = ["BodyConfig", "MassProperties"]


class BodyConfig(BaseModel):
    """标称质量与 FRD 惯量；逆惯量从同一矩阵派生。"""

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)
    mass_kg: float = Field(default=1.0, gt=0.0)
    inertia_kg_m2: tuple[tuple[float, float, float], ...] = (
        (0.10, 0.0, 0.0),
        (0.0, 0.12, 0.0),
        (0.0, 0.0, 0.15),
    )

    @model_validator(mode="after")
    def _validate_inertia(self) -> BodyConfig:
        """在配置边界核对惯量形状、对称性与正定性。"""
        value = np.asarray(self.inertia_kg_m2)
        if value.shape != (3, 3) or not np.allclose(value, value.T):
            raise ValueError("inertia must be a symmetric 3x3 matrix")
        if np.min(np.linalg.eigvalsh(value)) <= 0:
            raise ValueError("inertia must be positive definite")
        return self

    def rigid_body(self) -> RigidBody6DOFConfig:
        """显式构造 std 刚体配置，质量与逆惯量不由调用方重复维护。"""
        inertia = np.asarray(self.inertia_kg_m2)
        return RigidBody6DOFConfig(
            enable_external_mass=True,
            enable_geodetic_output=False,
            mass=self.mass_kg,
            inertia=inertia.tolist(),
            inertia_inv=np.linalg.inv(inertia).tolist(),
        )


@fr.block(config=BodyConfig)
def MassProperties(cfg: BodyConfig) -> None:
    """提供一个共享质量参数和从已校验配置派生的惯量。

    Args:
        cfg: 标称质量 kg 和 FRD 惯量 kg·m²。
    """
    body = cfg.rigid_body()
    mass = fr.param("mass_kg", (1,), default=[body.mass], unit="kg")
    fr.output("mass", mass, unit="kg")
    fr.output("inertia", fr.math.matrix(body.inertia), unit="kg*m^2")
    fr.output("inertia_inv", fr.math.matrix(body.inertia_inv), unit="1/(kg*m^2)")
