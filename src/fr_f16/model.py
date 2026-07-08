"""F-16 HIFI aerodynamic coefficients and SI load expressions."""

from __future__ import annotations

from typing import NamedTuple

import fly_ruler_core as fr
from fly_ruler_core import Signal
from fly_ruler_std.libs.atmosphere import atmos76
from fly_ruler_std.libs.units import Length, Pressure, Speed


class AtmosResult(NamedTuple):
    """pyf16 atmosphere result converted to SI pressure units."""

    mach: Signal
    qbar_pa: Signal
    ps_pa: Signal
    qbar_psf: Signal
    ps_psf: Signal


class AeroCoefficients(NamedTuple):
    """F-16 coefficient order used by pyf16."""

    c_x: Signal
    c_z: Signal
    c_m: Signal
    c_y: Signal
    c_n: Signal
    c_l: Signal


class AeroLoads(NamedTuple):
    """F-16 aerodynamic loads and derived air-data in SI units."""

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
    """pyf16 atmosphere approximation with SI inputs and pressure outputs."""

    altitude_ft = altitude_m / Length.FT_TO_M
    velocity_fps = tas_mps / Speed.FPS_TO_MPS
    rho0 = 2.377e-3
    tfac = 1.0 - 0.703e-5 * altitude_ft
    temp = fr.math.if_else(altitude_ft >= 35000.0, 390.0, 519.0 * tfac)
    mach = velocity_fps / fr.math.sqrt(1.4 * 1716.3 * temp)
    rho = rho0 * tfac**4.14
    qbar_psf = 0.5 * rho * velocity_fps**2
    ps_raw = 1715.0 * rho * temp
    ps_psf = fr.math.if_else(fr.math.abs(ps_raw) < 1.0e-6, 1715.0, ps_raw)
    return AtmosResult(
        mach=mach,
        qbar_pa=qbar_psf * Pressure.PSF_TO_PA,
        ps_pa=ps_psf * Pressure.PSF_TO_PA,
        qbar_psf=qbar_psf,
        ps_psf=ps_psf,
    )


def atmos76_si(altitude_m: Signal, tas_mps: Signal) -> AtmosResult:
    """std atmos76 air-data result adapted to the F-16 atmosphere interface."""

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
