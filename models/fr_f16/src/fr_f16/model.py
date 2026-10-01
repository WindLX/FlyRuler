"""F-16 HIFI 气动系数与 SI 载荷表达式。"""

from __future__ import annotations

from typing import NamedTuple

import fly_ruler_core as fr
from fly_ruler_core import Signal
from fly_ruler_std.libs.atmosphere import atmos76
from fly_ruler_std.libs.units import Length, Pressure, Speed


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


class AeroCoefficients(NamedTuple):
    """pyf16 使用的 F-16 气动系数顺序。

    Attributes:
        c_x: 轴向力系数 CX。
        c_z: 法向力系数 CZ。
        c_m: 俯仰力矩系数 Cm。
        c_y: 侧向力系数 CY。
        c_n: 偏航力矩系数 Cn。
        c_l: 滚转力矩系数 Cl。
    """

    c_x: Signal
    c_z: Signal
    c_m: Signal
    c_y: Signal
    c_n: Signal
    c_l: Signal


class AeroLoads(NamedTuple):
    """SI 单位的 F-16 气动载荷与派生大气数据。

    Attributes:
        coefficients: 6 元系数向量 ``[CX, CZ, Cm, CY, Cn, Cl]``。
        force_body: FRD 机体力 ``[N]``。
        moment_body: FRD 机体力矩 ``[N*m]``。
        mach: 马赫数。
        qbar_pa: 动压 ``[Pa]``。
        ps_pa: 静压 ``[Pa]``。
        tas: 真空速 ``[m/s]``。
        alpha: 迎角 ``[rad]``。
        beta: 侧滑角 ``[rad]``。
    """

    coefficients: Signal
    force_body: Signal
    moment_body: Signal
    mach: Signal
    qbar_pa: Signal
    ps_pa: Signal
    tas: Signal
    alpha: Signal
    beta: Signal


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
