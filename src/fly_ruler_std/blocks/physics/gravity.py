from __future__ import annotations

import fly_ruler_core as fr
from pydantic import BaseModel, Field


class ConstantGravityConfig(BaseModel):
    g0: float = Field(9.80665, description="Gravity acceleration constant (m/s^2)")
    enable_external_mass: bool = Field(
        False, description="Whether mass is provided as external input"
    )
    mass: list[float] = Field(default=[1.0], description="Mass of the vehicle (kg)")


_DEFAULT_CONSTANT_GRAVITY_CONFIG = ConstantGravityConfig()


@fr.block
def ConstantGravity(cfg: ConstantGravityConfig = _DEFAULT_CONSTANT_GRAVITY_CONFIG):
    """Low-fidelity constant gravity model in NED frame."""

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
    fr.effects(gravity_norm=mass * g0)


class WGS84GravityConfig(BaseModel):
    enable_external_mass: bool = Field(
        False, description="Whether mass is provided as external input"
    )
    mass: list[float] = Field(default=[1.0], description="Mass of the vehicle (kg)")


_DEFAULT_WGS84_GRAVITY_CONFIG = WGS84GravityConfig()


@fr.block
def WGS84Gravity(cfg: WGS84GravityConfig = _DEFAULT_WGS84_GRAVITY_CONFIG):
    """WGS84 Somigliana gravity model with inverse-square altitude correction."""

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
    g_ned = mass * fr.math.vector([0.0, 0.0, g_h[0]])

    fr.output(
        "g_ned",
        g_ned,
        dim=(3,),
        unit="N",
        description="Gravity force vector in NED frame",
    )
    fr.effects(gravity_norm=mass * fr.math.vector([g_h[0]]))
