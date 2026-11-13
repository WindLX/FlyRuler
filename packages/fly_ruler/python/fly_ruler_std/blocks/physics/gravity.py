"""重力 Block，含常值与 WGS84 两种模型。"""

from __future__ import annotations

from fly_ruler_core import api as fr
from pydantic import BaseModel, Field


class ConstantGravityConfig(BaseModel):
    """常值重力模型的编译期配置。"""

    g0: float = Field(
        default=9.80665, description="Gravity acceleration constant (m/s^2)"
    )
    """重力加速度常数，单位 m/s^2，默认 9.80665。"""
    enable_external_mass: bool = Field(
        default=False, description="Whether mass is provided as external input"
    )
    """质量是否由外部输入提供，为 `False` 时声明为参数。"""
    mass: list[float] = Field(default=[1.0], description="Mass of the vehicle (kg)")
    """飞行器质量向量，单位 kg，仅在质量为参数时使用。"""


_DEFAULT_CONSTANT_GRAVITY_CONFIG = ConstantGravityConfig()


@fr.block(config=ConstantGravityConfig)
def ConstantGravity(
    cfg: ConstantGravityConfig = _DEFAULT_CONSTANT_GRAVITY_CONFIG,
) -> None:
    """构造 NED 系下的常值重力模型。

    Args:
        cfg: 重力配置，给出 `g0`、质量来源与质量取值。

    Note:
        输出 `g_ned` 为 NED 系重力力矢量 `[0, 0, mass * g0]`，单位 N；
        参数 `g0` 为重力加速度。`cfg.enable_external_mass` 为 `True`
        时质量来自输入 `mass`，否则来自参数 `mass`。效应
        `gravity_norm` 记录重力大小。

    Examples:
        ```python
        @fr.system
        def Sys():
            gravity = ConstantGravity("gravity")
            fr.export(g_ned=gravity.g_ned)
        ```
    """

    g0 = fr.param("g0", (1,), default=[cfg.g0], unit="m/s^2")
    if cfg.enable_external_mass:
        mass = fr.input("mass", (1,), unit="kg", description="Mass of the vehicle")
    else:
        mass = fr.param(
            "mass",
            (1,),
            default=cfg.mass,
            unit="kg",
            description="Mass of the vehicle",
        )

    # Use explicit vector instead of concatenate to avoid dim-inference issues
    g_ned = mass * fr.math.vector([0.0, 0.0, g0[0]])

    fr.output(
        "g_ned",
        g_ned,
        dim=(3,),
        unit="N",
        description="Gravity force vector in NED frame",
    )
    fr.effect("gravity_norm", mass * g0, unit="N", description="重力大小")


class WGS84GravityConfig(BaseModel):
    """WGS84 重力模型的编译期配置。"""

    enable_external_mass: bool = Field(
        default=False, description="Whether mass is provided as external input"
    )
    """质量是否由外部输入提供，为 `False` 时声明为参数。"""
    mass: list[float] = Field(default=[1.0], description="Mass of the vehicle (kg)")
    """飞行器质量向量，单位 kg，仅在质量为参数时使用。"""


_DEFAULT_WGS84_GRAVITY_CONFIG = WGS84GravityConfig()


@fr.block(config=WGS84GravityConfig)
def WGS84Gravity(cfg: WGS84GravityConfig = _DEFAULT_WGS84_GRAVITY_CONFIG) -> None:
    """构造带高度修正的 WGS84 Somigliana 重力模型。

    Args:
        cfg: 重力配置，给出质量来源与质量取值。

    Note:
        输入 `lla` 为大地坐标 `[纬度, 经度, 高度]`，单位 deg,deg,m；
        输出 `g_ned` 为 NED 系重力力矢量，单位 N。模型先按 Somigliana
        公式由纬度计算海平面重力，再按 `(re / (re + h))^2` 做反平方
        高度修正。质量来自输入或参数 `mass`。

    Examples:
        ```python
        @fr.system
        def Sys():
            lla = fr.input("lla", (3,))
            gravity = WGS84Gravity("gravity")
            lla >> gravity.lla
            fr.export(g_ned=gravity.g_ned)
        ```
    """

    m = fr.math
    lla = fr.input("lla", (3,), unit="deg,deg,m", description="Geodetic position")
    if cfg.enable_external_mass:
        mass = fr.input("mass", (1,), unit="kg", description="Mass of the vehicle")
    else:
        mass = fr.param(
            "mass",
            (1,),
            default=cfg.mass,
            unit="kg",
            description="Mass of the vehicle",
        )

    ge = 9.7803253359
    k = 0.00193185265241
    e2 = 0.00669437999014
    re = 6378137.0

    lat_rad = m.radians(lla[0])
    sin_lat = m.sin(lat_rad)
    sin2_lat = sin_lat * sin_lat
    g0 = ge * (1.0 + k * sin2_lat) / m.sqrt(1.0 - e2 * sin2_lat)
    ratio = re / (re + lla[2])
    g_h = g0 * (ratio * ratio)

    # Use explicit vector instead of concatenate
    g_ned = mass * fr.math.vector([0.0, 0.0, g_h])

    fr.output(
        "g_ned",
        g_ned,
        dim=(3,),
        unit="N",
        description="Gravity force vector in NED frame",
    )
    fr.effect(
        "gravity_norm", mass * fr.math.vector([g_h]), unit="N", description="重力大小"
    )
