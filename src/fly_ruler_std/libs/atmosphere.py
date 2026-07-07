"""
标准大气模型 (US Standard Atmosphere 1976)。

所有方法返回 ``fr.Signal`` 表达式，可在 ``@fr.block`` 中直接使用。
"""

from __future__ import annotations

from typing import NamedTuple

import fly_ruler_core as fr
from fly_ruler_core import Signal


class AtmResult(NamedTuple):
    """Atmos76 return type — dict-like with known keys."""

    density: Signal
    pressure: Signal
    temperature: Signal
    speed_of_sound: Signal
    pressure_ratio: Signal
    density_ratio: Signal
    sqrt_density_ratio: Signal
    temp_ratio: Signal


def atmos76(altitude: Signal) -> AtmResult:
    """
    US Standard Atmosphere 1976 (简化到对流层/平流层过渡)。

    Args:
        altitude: 几何高度 (m)

    Returns:
        dict with keys: density, pressure, temperature, speed_of_sound,
                        pressure_ratio, density_ratio, temp_ratio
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
        speed_of_sound=fr.math.sqrt(gamma * R * T + 1e-8),
        pressure_ratio=delta,
        density_ratio=sigma,
        sqrt_density_ratio=fr.math.sqrt(sigma),
        temp_ratio=theta,
    )
