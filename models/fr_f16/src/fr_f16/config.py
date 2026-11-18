"""F-16 局部配置的整机聚合与共享几何注入。"""

from __future__ import annotations

import numpy as np
from fly_ruler_std.blocks.physics import GroundContactConfig, GroundContactPointConfig
from fly_ruler_std.libs.units import Force, Length
from pydantic import BaseModel, ConfigDict, Field

from .components.actuator import F16ControlLimits
from .components.aero import F16AeroConfig
from .components.airdata import F16AtmosphereModel
from .components.lef import F16LEFConfig
from .components.mass import F16MassConfig
from .components.propulsion import F16PropulsionConfig
from .components.sensor import F16SensorNoiseConfig
from .components.wind import F16WindConfig

__all__ = ["F16Config"]


class F16Config(BaseModel):
    """组合物理配置，运行期初值由 init 模块提供。

    Attributes:
        mass: 质量与惯量。
        aero: HIFI 几何、包线与大气。
        actuator: 四通道执行机构限幅。
        lef: 前缘襟翼调度大气。
        wind: 稳态风与 Dryden 尺度。
        propulsion: 轴向推力扰动。
        sensor_noise: 23 通道噪声尺度。
        ground: std 起落架接触配置，默认关闭。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")
    """冻结整机聚合；std ground 保留其自身的可变契约。"""
    mass: F16MassConfig = Field(default_factory=F16MassConfig)
    aero: F16AeroConfig = Field(default_factory=F16AeroConfig)
    actuator: F16ControlLimits = Field(default_factory=F16ControlLimits)
    lef: F16LEFConfig = Field(default_factory=F16LEFConfig)
    wind: F16WindConfig = Field(default_factory=F16WindConfig)
    propulsion: F16PropulsionConfig = Field(default_factory=F16PropulsionConfig)
    sensor_noise: F16SensorNoiseConfig = Field(default_factory=F16SensorNoiseConfig)
    ground: GroundContactConfig = Field(
        default_factory=lambda: _build_ground_config(F16MassConfig())
    )

    @classmethod
    def default(
        cls,
        *,
        enable_ground: bool = False,
        atmosphere: F16AtmosphereModel = "pyf16",
        mass: F16MassConfig | None = None,
        aero: F16AeroConfig | None = None,
    ) -> F16Config:
        """显式注入共享翼展、大气与起落架静载荷。

        Args:
            enable_ground: 是否装配地面接触。
            atmosphere: 气动与 LEF 的共同大气口径；显式 aero 优先。
            mass: 标称质量配置，省略用默认。
            aero: 气动配置，省略按 atmosphere 构造。

        Returns:
            新配置；后续替换局部配置不会隐式重建其他模块。
        """
        mass = F16MassConfig() if mass is None else mass
        aero = F16AeroConfig(atmosphere=atmosphere) if aero is None else aero
        ground = _build_ground_config(mass)
        ground.enabled = enable_ground
        return cls(
            mass=mass,
            aero=aero,
            lef=F16LEFConfig(atmosphere=aero.atmosphere),
            wind=F16WindConfig(wing_span=aero.b),
            ground=ground,
        )


def _build_ground_config(
    constants: F16MassConfig,
) -> GroundContactConfig:
    """把公开的 JSBSim F-16A 机轮与支柱数据换算到 FRD/SI。

    Args:
        constants: 植物常数，用于由全机重量反解静支撑载荷。

    Returns:
        含前轮和左右主轮的 ``GroundContactConfig``。
    """

    inch_to_m = Length.ft_to_m(1.0) / 12.0
    source_cg = np.array([-193.0, 0.0, -5.1])
    source_points = np.array(
        [
            [-299.6, 0.0, -72.0],
            [-158.6, -48.0, -71.6],
            [-158.6, 48.0, -71.6],
        ]
    )
    points_body = source_points - source_cg
    points_body[:, 0] *= -1.0
    points_body[:, 2] *= -1.0
    points_body *= inch_to_m
    force_per_length = Force.lbf_to_n(1.0) / Length.ft_to_m(1.0)
    stiffness = np.array([17_250.0, 37_500.0, 37_500.0]) * force_per_length
    damping = np.array([4_250.0, 7_500.0, 7_500.0]) * force_per_length
    weight = constants.mass * 9.80665
    support_matrix = np.vstack([np.ones(3), points_body[:, 0], points_body[:, 1]])
    static_loads = np.linalg.solve(support_matrix, np.array([weight, 0.0, 0.0]))
    names = ("nose", "main_left", "main_right")
    return GroundContactConfig(
        enabled=False,
        contacts=[
            GroundContactPointConfig(
                name=name,
                point_body=point.tolist(),
                normal_stiffness=float(wheel_stiffness),
                normal_damping=float(wheel_damping),
                rolling_resistance_coefficient=0.02,
                lateral_friction_coefficient=0.5,
                max_normal_force=float(10.0 * static_load),
            )
            for name, point, wheel_stiffness, wheel_damping, static_load in zip(
                names, points_body, stiffness, damping, static_loads, strict=True
            )
        ],
    )
