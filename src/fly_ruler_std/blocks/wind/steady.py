"""
风切变模型 Component。

实现基于 MIL-F-8785C 的风切变计算。
"""

import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel, Field

from fly_ruler_std.libs.units import Length


class WindShearConfig(BaseModel):
    runway_altitude: float = Field(0.0, description="Runway altitude in meters")
    expose_params: bool = Field(
        True, description="Declare runway altitude as a runtime parameter"
    )


_DEFAULT_SHEAR_CONFIG = WindShearConfig()


@fr.block
def WindShear(cfg: WindShearConfig = _DEFAULT_SHEAR_CONFIG):
    """
    风切变模型 Component。
    实现基于 MIL-F-8785C 的风切变计算。

    端口:
        altitude: 高度 (m)
        shear_factor: 风切变因子
    """
    altitude = fr.input(
        "altitude", (1,), unit="m", description="Altitude above ground level"
    )
    if cfg.expose_params:
        runway_alt = fr.param(
            "runway_altitude",
            (1,),
            unit="m",
            default=np.array([cfg.runway_altitude]),
            description="Runway altitude in meters",
        )
    else:
        runway_alt = fr.math.vector(np.array([cfg.runway_altitude]))

    altitude_ft = Length.m_to_ft(altitude)
    runway_ft = Length.m_to_ft(runway_alt)
    ref_alt_ft = fr.math.clip(altitude_ft - runway_ft, 1, 1000)
    shear = (1 / 1.8) * (
        fr.math.log(ref_alt_ft * 1 / 0.15)
        / fr.math.log(fr.math.vector(np.array([20 / 0.15])))
    )

    fr.output(
        "shear_factor",
        shear,
        dim=(1,),
        unit="dimensionless",
        description="Wind shear factor",
    )


class SteadyWindConfig(BaseModel):
    enable_wind_shear: bool = Field(
        False, description="Enable wind shear effect based on altitude"
    )


_DEFAULT_STEADY_CONFIG = SteadyWindConfig()


@fr.block
def SteadyWind(cfg: SteadyWindConfig = _DEFAULT_STEADY_CONFIG):
    """
    稳定风模型 Component。
    计算机体轴系下的稳定风速矢量。

    端口:
        quat: 姿态四元数 (Body to NED)
        wind_speed: 参考高度风速 (m/s)
        wind_direction: 参考高度风向 (deg)
        [wind_shear_factor]: 风切变因子 (enable_wind_shear=True 时)
        steady_wind: 机体轴系稳定风速 (m/s)
    """
    from fly_ruler_std.libs.rotation import Quaternion

    quat = fr.input(
        "quat", (4,), unit="dimensionless", description="Body to NED quaternion"
    )
    ws = fr.input(
        "wind_speed", (1,), unit="m/s", description="Wind speed at reference altitude"
    )
    wd = fr.input(
        "wind_direction",
        (1,),
        unit="deg",
        description="Wind direction at reference altitude",
    )

    if cfg.enable_wind_shear:
        shear = fr.input("wind_shear_factor", (1,), description="Wind shear factor")
    else:
        shear = fr.math.vector(np.array([1.0]))

    # NED 系中的风矢量
    ws_value = ws[0]
    wd_value = wd[0]
    shear_value = shear[0]

    V_wind_ned = (
        -ws_value
        * fr.math.vector(
            [
                fr.math.cos(fr.math.radians(wd_value)),
                fr.math.sin(fr.math.radians(wd_value)),
                0.0,
            ]
        )
        * shear_value
    )

    # 旋转到机体轴系
    q_nb = Quaternion.conjugate(quat)
    V_wind_body = Quaternion.rotate_vector(q_nb, V_wind_ned)

    fr.output(
        "steady_wind",
        V_wind_body,
        dim=(3,),
        unit="m/s",
        description="Steady wind in body frame",
    )
