"""基于 MIL-F-8785C 的风切变与稳定风 Block。"""

import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel, Field

from fly_ruler_std.libs.units import Length


class WindShearConfig(BaseModel):
    """风切变模型的编译期配置。"""

    runway_altitude: float = Field(0.0, description="Runway altitude in meters")
    """跑道高度，单位 m，用于计算离地高度。"""
    expose_params: bool = Field(
        True, description="Declare runway altitude as a runtime parameter"
    )
    """是否把跑道高度声明为运行时参数。"""


_DEFAULT_SHEAR_CONFIG = WindShearConfig()


@fr.block
def WindShear(cfg: WindShearConfig = _DEFAULT_SHEAR_CONFIG):
    """按 MIL-F-8785C 对数风廓线计算风切变因子。

    Args:
        cfg: 风切变配置，`runway_altitude` 为跑道高度，`expose_params`
            决定跑道高度是参数还是常量。

    Note:
        输入 `altitude` 为离地高度，单位 m。计算先把高度换算成英尺并把
        参考高度截断到 `[1, 1000]` ft，再按
        `1 / 1.8 * ln(h / 0.15) / ln(20 / 0.15)` 取剪切因子。输出
        `shear_factor` 为无量纲因子。

    Examples:
        ```python
        @fr.system
        def Sys():
            altitude = fr.input("altitude", (1,))
            shear = WindShear(WindShearConfig(expose_params=False), name="shear")
            altitude >> shear.altitude
            fr.export(factor=shear.shear_factor)
        ```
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
    """稳定风模型的编译期配置。"""

    enable_wind_shear: bool = Field(
        False, description="Enable wind shear effect based on altitude"
    )
    """是否接收风切变因子输入，为 `False` 时因子取 1。"""


_DEFAULT_STEADY_CONFIG = SteadyWindConfig()


@fr.block
def SteadyWind(cfg: SteadyWindConfig = _DEFAULT_STEADY_CONFIG):
    """把参考高度风速与风向投影为机体系稳定风。

    Args:
        cfg: 稳定风配置，`enable_wind_shear` 决定是否接收切变因子。

    Note:
        输入 `DCM` 为体 FRD 到 NED 的方向余弦矩阵，`wind_speed` 与
        `wind_direction` 为参考高度风速与风向；启用切变时另有输入
        `wind_shear_factor`。风矢量在水平面内按风向分解并乘切变因子，
        再左乘 `DCM.T` 得机体系风速。输出 `steady_wind` 为机体系风速，
        单位 m/s。

    Examples:
        ```python
        @fr.system
        def Sys():
            dcm = fr.input("DCM", (3, 3))
            speed = fr.input("wind_speed", (1,))
            direction = fr.input("wind_direction", (1,))
            wind = SteadyWind(SteadyWindConfig(), name="wind")
            dcm >> wind.DCM
            speed >> wind.wind_speed
            direction >> wind.wind_direction
            fr.export(steady=wind.steady_wind)
        ```
    """
    DCM = fr.input(
        "DCM", (3, 3), unit="dimensionless", description="Body-FRD to NED DCM"
    )
    ws = fr.input(
        "wind_speed", (1,), unit="m/s", description="Wind speed at reference altitude"
    )
    wd = fr.input(
        "wind_direction",
        (1,),
        unit="rad",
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
                fr.math.cos(wd_value),
                fr.math.sin(wd_value),
                0.0,
            ]
        )
        * shear_value
    )

    # 旋转到机体轴系
    V_wind_body = DCM.T @ V_wind_ned

    fr.output(
        "steady_wind",
        V_wind_body,
        dim=(3,),
        unit="m/s",
        description="Steady wind in body frame",
    )


__all__ = [
    "WindShearConfig",
    "WindShear",
    "SteadyWindConfig",
    "SteadyWind",
]
