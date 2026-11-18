"""F-16 空气数据与前缘襟翼初值的数值契约。"""

from __future__ import annotations

from typing import Literal, NamedTuple

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core.api.types import Signal
from fly_ruler_std.libs.atmosphere import atmos76
from fly_ruler_std.libs.units import Angle, Length, Pressure, Speed

F16AtmosphereModel = Literal["pyf16", "atmos76"]
"""可选 pyf16 参考大气或 US Standard 1976。"""

__all__ = ["F16AtmosphereModel", "AtmosResult", "atmosphere_si", "initial_lef"]


class AtmosResult(NamedTuple):
    """换算到 SI 压力单位的 pyf16 大气结果。

    Attributes:
        mach: 马赫数。
        qbar_pa: 动压 ``[Pa]``。
        ps_pa: 静压 ``[Pa]``。
        qbar_psf: 动压 ``[psf]``，保留源单位。
        ps_psf: 静压 ``[psf]``，保留源单位。
    """

    mach: Signal
    qbar_pa: Signal
    ps_pa: Signal
    qbar_psf: Signal
    ps_psf: Signal


def pyf16_atmos_si(altitude_m: Signal, tas_mps: Signal) -> AtmosResult:
    """用 SI 输入和压力输出复现 pyf16 大气近似。

    该近似使用源模型的温跃层假设：高度超过 35000 ft 时温度固定为 390 R，
    否则按 519 R 的线性递减率计算。

    Args:
        altitude_m: 海拔高度 ``[m]``。
        tas_mps: 真空速 ``[m/s]``。

    Returns:
        含马赫数、SI 与 psf 压力的 ``AtmosResult``。
    """

    altitude_ft = altitude_m / Length.FT_TO_M
    velocity_fps = tas_mps / Speed.FPS_TO_MPS
    rho0 = 2.377e-3
    tfac = 1.0 - 0.703e-5 * altitude_ft
    temp = fr.math.if_else(altitude_ft >= 35000.0, 390.0, 519.0 * tfac)
    mach = velocity_fps / fr.math.sqrt(1.4 * 1716.3 * temp)
    rho = rho0 * tfac**4.14
    qbar_psf = 0.5 * rho * velocity_fps**2
    ps_psf = 1715.0 * rho * temp
    return AtmosResult(
        mach=mach,
        qbar_pa=qbar_psf * Pressure.PSF_TO_PA,
        ps_pa=ps_psf * Pressure.PSF_TO_PA,
        qbar_psf=qbar_psf,
        ps_psf=ps_psf,
    )


def atmos76_si(altitude_m: Signal, tas_mps: Signal) -> AtmosResult:
    """把 std 的 atmos76 空气数据适配到 F-16 大气接口。

    Args:
        altitude_m: 海拔高度 ``[m]``，内部按对流层顶截断。
        tas_mps: 真空速 ``[m/s]``。

    Returns:
        含马赫数、SI 与 psf 压力的 ``AtmosResult``。
    """

    atmosphere = atmos76(altitude_m)
    mach = tas_mps / atmosphere.speed_of_sound
    qbar_pa = 0.5 * atmosphere.density * tas_mps**2
    ps_pa = atmosphere.pressure
    return AtmosResult(
        mach=mach,
        qbar_pa=qbar_pa,
        ps_pa=ps_pa,
        qbar_psf=qbar_pa / Pressure.PSF_TO_PA,
        ps_psf=ps_pa / Pressure.PSF_TO_PA,
    )


def atmosphere_si(
    atmosphere: F16AtmosphereModel, altitude_m: Signal, tas_mps: Signal
) -> AtmosResult:
    """按编译期配置选择 SI 空气数据表达式。

    Args:
        atmosphere: pyf16 或 atmos76 大气口径。
        altitude_m: 海拔高度 [m]。
        tas_mps: 真空速 [m/s]。

    Returns:
        含 SI 与 psf 压力的符号空气数据。

    Raises:
        ValueError: 大气口径未受支持。
    """
    match atmosphere:
        case "pyf16":
            return pyf16_atmos_si(altitude_m, tas_mps)
        case "atmos76":
            return atmos76_si(altitude_m, tas_mps)
        case _:
            raise ValueError(f"unsupported F-16 atmosphere model: {atmosphere}")


def _pyf16_qbar_ps(altitude_m: float, tas_mps: float) -> tuple[float, float]:
    """返回 pyf16 psf 单位下自洽的动压与静压。

    Args:
        altitude_m: 海拔高度 ``[m]``。
        tas_mps: 真空速 ``[m/s]``。

    Returns:
        ``(qbar, ps)``，两者同为 psf 单位。
    """

    altitude_ft = Length.m_to_ft(altitude_m)
    velocity_fps = Speed.mps_to_fps(tas_mps)
    rho0 = 2.377e-3
    tfac = 1.0 - 0.703e-5 * altitude_ft
    temp = 390.0 if altitude_ft >= 35000.0 else 519.0 * tfac
    rho = rho0 * tfac**4.14
    qbar = 0.5 * rho * velocity_fps**2
    return qbar, 1715.0 * rho * temp


def _atmos76_qbar_ps(altitude_m: float, tas_mps: float) -> tuple[float, float]:
    """返回 SI 单位下自洽的动压与静压。

    Args:
        altitude_m: 海拔高度 ``[m]``，内部按对流层顶截断。
        tas_mps: 真空速 ``[m/s]``。

    Returns:
        ``(qbar_pa, ps_pa)``，两者同为 Pa。
    """

    r_air = 287.05287
    earth_radius = 6_356_766.0
    sea_level_temperature = 288.15
    sea_level_pressure = 101_325.0
    lapse_rate = -0.0065
    gravity = 9.80665

    geopotential_altitude = (earth_radius * altitude_m) / (earth_radius + altitude_m)
    h = float(np.clip(geopotential_altitude, 0.0, 11_000.0))
    temperature = sea_level_temperature + lapse_rate * h
    theta = temperature / sea_level_temperature
    pressure = sea_level_pressure * theta ** (-gravity / (r_air * lapse_rate))
    density = pressure / (r_air * temperature)
    qbar = 0.5 * density * tas_mps**2
    return qbar, pressure


def initial_lef(
    altitude_m: float,
    tas_mps: float,
    alpha_rad: float,
    atmosphere: F16AtmosphereModel = "pyf16",
) -> float:
    """计算配平状态下的前缘襟翼角。

    Args:
        altitude_m: 海拔高度 ``[m]``。
        tas_mps: 真空速 ``[m/s]``。
        alpha_rad: 迎角 ``[rad]``。
        atmosphere: 空气数据模型，``"pyf16"`` 或 ``"atmos76"``。

    Returns:
        前缘襟翼角 ``[rad]``，裁剪到 0~25 deg 等效范围。

    Raises:
        ValueError: ``atmosphere`` 不是支持的模型名。
    """

    if atmosphere == "pyf16":
        qbar, ps = _pyf16_qbar_ps(altitude_m, tas_mps)
    elif atmosphere == "atmos76":
        qbar, ps = _atmos76_qbar_ps(altitude_m, tas_mps)
    else:
        raise ValueError(f"unsupported F-16 atmosphere model: {atmosphere}")

    lef_deg = 1.38 * (alpha_rad * Angle.RAD_TO_DEG) - 9.05 * qbar / ps + 1.45
    return float(np.clip(lef_deg, 0.0, 25.0) * Angle.DEG_TO_RAD)
