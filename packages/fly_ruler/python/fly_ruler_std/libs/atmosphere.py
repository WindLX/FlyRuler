"""
标准大气模型 (US Standard Atmosphere 1976)。

所有函数返回 `Signal` 表达式，可在 `@fr.block` 中直接使用；对外的
长度、压力与温度单位分别为 m、Pa 与 K。
"""

from __future__ import annotations

from typing import NamedTuple

from fly_ruler_core import api as fr
from fly_ruler_core.api.types import Signal


class AtmResult(NamedTuple):
    """由 `atmos76` 返回的大气状态，各字段为随高度变化的信号。"""

    density: Signal
    """空气密度 (kg/m³)。"""
    pressure: Signal
    """静压 (Pa)。"""
    temperature: Signal
    """温度 (K)。"""
    speed_of_sound: Signal
    """声速 (m/s)。"""
    pressure_ratio: Signal
    """压力比 `p / p0`。"""
    density_ratio: Signal
    """密度比 `rho / rho0`。"""
    sqrt_density_ratio: Signal
    """密度比的平方根 `sqrt(rho / rho0)`，用于当量空速换算。"""
    temp_ratio: Signal
    """温度比 `T / T0`。"""


def atmos76(altitude: Signal) -> AtmResult:
    """
    计算 US Standard Atmosphere 1976 大气状态。

    模型覆盖对流层与平流层，几何高度被裁剪到 0–11000 m。

    Args:
        altitude: 几何高度 (m)。

    Returns:
        AtmResult: 密度 (kg/m³)、压力 (Pa)、温度 (K)、声速 (m/s) 及四个
        无量纲比值随高度变化的信号。

    Examples:
        ```python
        from fly_ruler_core import api as fr
        from fly_ruler_std.libs.atmosphere import atmos76

        @fr.block
        def AirData():
            altitude = fr.input("altitude", (1,), unit="m")
            atmosphere = atmos76(altitude)
            fr.output("density", atmosphere.density, dim=(1,), unit="kg/m^3")
        ```
    """
    R = 287.05287
    gamma = 1.4
    RE = 6356766.0
    T0 = 288.15
    P0 = 101325.0
    rho0 = 1.225
    L = -0.0065

    H: Signal = (RE * altitude) / (RE + altitude)
    H_clamped: Signal = fr.math.clip(H, 0.0, 11000.0)
    T: Signal = T0 + L * H_clamped

    theta: Signal = T / T0
    exponent: float = -9.80665 / (R * L)
    delta: Signal = theta**exponent
    pressure: Signal = P0 * delta
    density: Signal = pressure / (R * T)
    sigma: Signal = density / rho0

    return AtmResult(
        density=density,
        pressure=pressure,
        temperature=T,
        speed_of_sound=fr.math.sqrt(gamma * R * T),
        pressure_ratio=delta,
        density_ratio=sigma,
        sqrt_density_ratio=fr.math.sqrt(sigma),
        temp_ratio=theta,
    )


__all__ = [
    "AtmResult",
    "atmos76",
]
