"""F-16 HIFI aerodynamic load block."""

from __future__ import annotations

from typing import Any, NamedTuple

import fly_ruler_core as fr
from fly_ruler_core import Signal
from fly_ruler_std.libs.coordinates import body_vel_to_aero_regularized
from fly_ruler_std.libs.units import Speed

from ..aero_data import ALPHA1, ALPHA2, BETA1, DH1, DH2, load_table, load_vector
from ..config import F16Config
from ..model import AtmosResult, atmos76_si, pyf16_atmos_si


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


def _atmosphere(cfg: F16Config, altitude_m: Signal, tas_mps: Signal) -> AtmosResult:
    if cfg.atmosphere == "pyf16":
        return pyf16_atmos_si(altitude_m, tas_mps)
    if cfg.atmosphere == "atmos76":
        return atmos76_si(altitude_m, tas_mps)
    raise ValueError(f"unsupported F-16 atmosphere model: {cfg.atmosphere}")


def _interp(
    name: str,
    axes: list[str],
    file_name: str,
    shape: tuple[int, ...],
    *args: Any,
) -> Signal:
    """Declare and call a scalar interpolation table."""
    return fr.resource.interpolator(
        name,
        grid_points=[load_vector(axis) for axis in axes],
        values=load_table(file_name, shape),
        method="linear",
    )(*args)[0]


def _hifi_base(
    alpha_deg: Signal, beta_deg: Signal, elevator_deg: Any
) -> tuple[Signal, ...]:
    cx = _interp(
        "cx0120",
        [ALPHA1, BETA1, DH1],
        "CX0120_ALPHA1_BETA1_DH1_201.dat",
        (20, 19, 5),
        alpha_deg,
        beta_deg,
        elevator_deg,
    )
    cz = _interp(
        "cz0120",
        [ALPHA1, BETA1, DH1],
        "CZ0120_ALPHA1_BETA1_DH1_301.dat",
        (20, 19, 5),
        alpha_deg,
        beta_deg,
        elevator_deg,
    )
    cm = _interp(
        "cm0120",
        [ALPHA1, BETA1, DH1],
        "CM0120_ALPHA1_BETA1_DH1_101.dat",
        (20, 19, 5),
        alpha_deg,
        beta_deg,
        elevator_deg,
    )
    cy = _interp(
        "cy0320",
        [ALPHA1, BETA1],
        "CY0320_ALPHA1_BETA1_401.dat",
        (20, 19),
        alpha_deg,
        beta_deg,
    )
    cn = _interp(
        "cn0120",
        [ALPHA1, BETA1, DH2],
        "CN0120_ALPHA1_BETA1_DH2_501.dat",
        (20, 19, 3),
        alpha_deg,
        beta_deg,
        elevator_deg,
    )
    cl = _interp(
        "cl0120",
        [ALPHA1, BETA1, DH2],
        "CL0120_ALPHA1_BETA1_DH2_601.dat",
        (20, 19, 3),
        alpha_deg,
        beta_deg,
        elevator_deg,
    )
    return cx, cz, cm, cy, cn, cl


def hifi_coefficients(
    cfg: F16Config,
    tas_mps: Signal,
    alpha_rad: Signal,
    beta_rad: Signal,
    omega_body: Signal,
    control: Signal,
    d_lef_rad: Signal,
) -> AeroCoefficients:
    """Compute HIFI coefficients from SI state/control signals."""

    const = cfg.constants
    alpha_deg = fr.math.degrees(alpha_rad)
    beta_deg = fr.math.degrees(beta_rad)
    elevator = fr.math.degrees(control[1])
    aileron = fr.math.degrees(control[2])
    rudder = fr.math.degrees(control[3])
    d_lef_deg = fr.math.degrees(d_lef_rad)
    p, q, r = omega_body[0], omega_body[1], omega_body[2]

    cx, cz, cm, cy, cn, cl = _hifi_base(alpha_deg, beta_deg, elevator)
    cx0, cz0, cm0, cy0, cn0, cl0 = _hifi_base(alpha_deg, beta_deg, 0.0)
    damping = fr.math.vector(
        [
            _interp("cx1120", [ALPHA1], "CX1120_ALPHA1_204.dat", (20,), alpha_deg),
            _interp("cy1320", [ALPHA1], "CY1320_ALPHA1_406.dat", (20,), alpha_deg),
            _interp("cy1220", [ALPHA1], "CY1220_ALPHA1_408.dat", (20,), alpha_deg),
            _interp("cz1120", [ALPHA1], "CZ1120_ALPHA1_304.dat", (20,), alpha_deg),
            _interp("cl1320", [ALPHA1], "CL1320_ALPHA1_606.dat", (20,), alpha_deg),
            _interp("cl1220", [ALPHA1], "CL1220_ALPHA1_608.dat", (20,), alpha_deg),
            _interp("cm1120", [ALPHA1], "CM1120_ALPHA1_104.dat", (20,), alpha_deg),
            _interp("cn1320", [ALPHA1], "CN1320_ALPHA1_506.dat", (20,), alpha_deg),
            _interp("cn1220", [ALPHA1], "CN1220_ALPHA1_508.dat", (20,), alpha_deg),
        ]
    )

    cx_lef = _interp(
        "cx0820",
        [ALPHA2, BETA1],
        "CX0820_ALPHA2_BETA1_202.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    cz_lef = _interp(
        "cz0820",
        [ALPHA2, BETA1],
        "CZ0820_ALPHA2_BETA1_302.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    cm_lef = _interp(
        "cm0820",
        [ALPHA2, BETA1],
        "CM0820_ALPHA2_BETA1_102.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    cy_lef = _interp(
        "cy0820",
        [ALPHA2, BETA1],
        "CY0820_ALPHA2_BETA1_402.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    cn_lef = _interp(
        "cn0820",
        [ALPHA2, BETA1],
        "CN0820_ALPHA2_BETA1_502.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    cl_lef = _interp(
        "cl0820",
        [ALPHA2, BETA1],
        "CL0820_ALPHA2_BETA1_602.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    lef_coeff = fr.math.vector(
        [
            cx_lef - cx0,
            cz_lef - cz0,
            cm_lef - cm0,
            cy_lef - cy0,
            cn_lef - cn0,
            cl_lef - cl0,
        ]
    )
    damping_lef = fr.math.vector(
        [
            _interp("cx1420", [ALPHA2], "CX1420_ALPHA2_205.dat", (14,), alpha_deg),
            _interp("cy1620", [ALPHA2], "CY1620_ALPHA2_407.dat", (14,), alpha_deg),
            _interp("cy1520", [ALPHA2], "CY1520_ALPHA2_409.dat", (14,), alpha_deg),
            _interp("cz1420", [ALPHA2], "CZ1420_ALPHA2_305.dat", (14,), alpha_deg),
            _interp("cl1620", [ALPHA2], "CL1620_ALPHA2_607.dat", (14,), alpha_deg),
            _interp("cl1520", [ALPHA2], "CL1520_ALPHA2_609.dat", (14,), alpha_deg),
            _interp("cm1420", [ALPHA2], "CM1420_ALPHA2_105.dat", (14,), alpha_deg),
            _interp("cn1620", [ALPHA2], "CN1620_ALPHA2_507.dat", (14,), alpha_deg),
            _interp("cn1520", [ALPHA2], "CN1520_ALPHA2_509.dat", (14,), alpha_deg),
        ]
    )

    cy_r30 = _interp(
        "cy0720",
        [ALPHA1, BETA1],
        "CY0720_ALPHA1_BETA1_405.dat",
        (20, 19),
        alpha_deg,
        beta_deg,
    )
    cn_r30 = _interp(
        "cn0720",
        [ALPHA1, BETA1],
        "CN0720_ALPHA1_BETA1_503.dat",
        (20, 19),
        alpha_deg,
        beta_deg,
    )
    cl_r30 = _interp(
        "cl0720",
        [ALPHA1, BETA1],
        "CL0720_ALPHA1_BETA1_603.dat",
        (20, 19),
        alpha_deg,
        beta_deg,
    )
    cy_a20_raw = _interp(
        "cy0620",
        [ALPHA1, BETA1],
        "CY0620_ALPHA1_BETA1_403.dat",
        (20, 19),
        alpha_deg,
        beta_deg,
    )
    cy_a20_lef_raw = _interp(
        "cy0920",
        [ALPHA2, BETA1],
        "CY0920_ALPHA2_BETA1_404.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    cn_a20_raw = _interp(
        "cn0620",
        [ALPHA1, BETA1],
        "CN0620_ALPHA1_BETA1_504.dat",
        (20, 19),
        alpha_deg,
        beta_deg,
    )
    cn_a20_lef_raw = _interp(
        "cn0920",
        [ALPHA2, BETA1],
        "CN0920_ALPHA2_BETA1_505.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    cl_a20_raw = _interp(
        "cl0620",
        [ALPHA1, BETA1],
        "CL0620_ALPHA1_BETA1_604.dat",
        (20, 19),
        alpha_deg,
        beta_deg,
    )
    cl_a20_lef_raw = _interp(
        "cl0920",
        [ALPHA2, BETA1],
        "CL0920_ALPHA2_BETA1_605.dat",
        (14, 19),
        alpha_deg,
        beta_deg,
    )
    delta_cnbeta = _interp(
        "cn9999", [ALPHA1], "CN9999_ALPHA1_brett.dat", (20,), alpha_deg
    )
    delta_clbeta = _interp(
        "cl9999", [ALPHA1], "CL9999_ALPHA1_brett.dat", (20,), alpha_deg
    )
    delta_cm = _interp("cm9999", [ALPHA1], "CM9999_ALPHA1_brett.dat", (20,), alpha_deg)
    eta_el = _interp("eta_dh1", [DH1], "ETA_DH1_brett.dat", (5,), elevator)

    cy_r30 = cy_r30 - cy0
    cn_r30 = cn_r30 - cn0
    cl_r30 = cl_r30 - cl0
    cy_a20 = cy_a20_raw - cy0
    cy_a20_lef = cy_a20_lef_raw - cy_lef - cy_a20
    cn_a20 = cn_a20_raw - cn0
    cn_a20_lef = cn_a20_lef_raw - cn_lef - cn_a20
    cl_a20 = cl_a20_raw - cl0
    cl_a20_lef = cl_a20_lef_raw - cl_lef - cl_a20

    dail = aileron / 21.5
    drud = rudder / 30.0
    dlef = 1.0 - d_lef_deg / 25.0
    vt = fr.math.max(tas_mps, Speed.FPS_TO_MPS * 0.01)
    cbar_2vt = const.c_bar / (2.0 * vt)
    b_2vt = const.b / (2.0 * vt)

    cx_tot = (
        cx + lef_coeff[0] * dlef + cbar_2vt * (damping[0] + damping_lef[0] * dlef) * q
    )
    cz_tot = (
        cz + lef_coeff[1] * dlef + cbar_2vt * (damping[3] + damping_lef[3] * dlef) * q
    )
    cm_tot = (
        cm * eta_el
        + cz_tot * (const.x_cg_r - const.x_cg)
        + lef_coeff[2] * dlef
        + cbar_2vt * (damping[6] + damping_lef[6] * dlef) * q
        + delta_cm
    )
    cy_tot = (
        cy
        + lef_coeff[3] * dlef
        + (cy_a20 + cy_a20_lef * dlef) * dail
        + cy_r30 * drud
        + b_2vt * (damping[1] + damping_lef[1] * dlef) * r
        + b_2vt * (damping[2] + damping_lef[2] * dlef) * p
    )
    cn_tot = (
        cn
        + lef_coeff[4] * dlef
        - cy_tot * (const.x_cg_r - const.x_cg) * (const.c_bar / const.b)
        + (cn_a20 + cn_a20_lef * dlef) * dail
        + cn_r30 * drud
        + b_2vt * (damping[7] + damping_lef[7] * dlef) * r
        + b_2vt * (damping[8] + damping_lef[8] * dlef) * p
        + delta_cnbeta * beta_deg
    )
    cl_tot = (
        cl
        + lef_coeff[5] * dlef
        + (cl_a20 + cl_a20_lef * dlef) * dail
        + cl_r30 * drud
        + b_2vt * (damping[4] + damping_lef[4] * dlef) * r
        + b_2vt * (damping[5] + damping_lef[5] * dlef) * p
        + delta_clbeta * beta_deg
    )
    return AeroCoefficients(cx_tot, cz_tot, cm_tot, cy_tot, cn_tot, cl_tot)


def aero_loads(
    cfg: F16Config,
    vel_air_body: Signal,
    omega_air_body: Signal,
    altitude_m: Signal,
    control: Signal,
    d_lef_rad: Signal,
    coefficient_scale: Signal,
) -> AeroLoads:
    """Compute uncertain HIFI loads from air-relative FRD kinematics."""

    tas, alpha, beta = body_vel_to_aero_regularized(vel_air_body, speed_epsilon=1.0e-3)
    alpha = fr.math.clip(
        alpha, cfg.limits.alpha_limit_bottom, cfg.limits.alpha_limit_top
    )
    beta = fr.math.clip(beta, cfg.limits.beta_limit_bottom, cfg.limits.beta_limit_top)
    atmosphere = _atmosphere(cfg, altitude_m, tas)
    coeff = hifi_coefficients(cfg, tas, alpha, beta, omega_air_body, control, d_lef_rad)
    coefficients = (
        fr.math.vector(
            [coeff.c_x, coeff.c_z, coeff.c_m, coeff.c_y, coeff.c_n, coeff.c_l]
        )
        * coefficient_scale
    )

    qbar_s = atmosphere.qbar_pa * cfg.constants.s
    # Public coefficient order follows pyf16: [CX, CZ, Cm, CY, Cn, Cl].
    # Force/moment assembly maps that order back to FRD [X,Y,Z]/[L,M,N].
    force = fr.math.vector([coefficients[0], coefficients[3], coefficients[1]]) * qbar_s
    moment = fr.math.vector(
        [
            coefficients[5] * qbar_s * cfg.constants.b,
            coefficients[2] * qbar_s * cfg.constants.c_bar,
            coefficients[4] * qbar_s * cfg.constants.b,
        ]
    )
    return AeroLoads(
        coefficients=coefficients,
        force_body=force,
        moment_body=moment,
        mach=atmosphere.mach,
        qbar_pa=atmosphere.qbar_pa,
        ps_pa=atmosphere.ps_pa,
        tas=tas,
        alpha=alpha,
        beta=beta,
    )


@fr.block
def F16Aero(cfg: F16Config) -> None:
    """Compute uncertain F-16 HIFI force/moment from air-relative motion.

    The six relative coefficient perturbations follow the exported pyf16 order
    ``[CX, CZ, Cm, CY, Cn, Cl]``. Zero perturbation preserves the nominal HIFI
    lookup result exactly.
    """

    vel_body = fr.input("vel_body", (3,), unit="m/s")
    omega_body = fr.input("omega_body", (3,), unit="rad/s")
    wind_uvw = fr.input("wind_uvw", (3,), unit="m/s")
    wind_omega = fr.input("wind_omega", (3,), unit="rad/s")
    altitude = fr.input("altitude", (1,), unit="m")
    control = fr.input(
        "control", (4,), description="[thrust_N, ele_rad, ail_rad, rud_rad]"
    )
    d_lef = fr.input("d_lef", (1,), unit="rad")
    coefficient_scale = 1.0 + fr.math.clip(
        fr.param(
            "coefficient_unc",
            (6,),
            default=[0.0] * 6,
            description="Relative coefficient uncertainty [CX, CZ, Cm, CY, Cn, Cl]",
        ),
        -cfg.uncertainty.relative_limit,
        cfg.uncertainty.relative_limit,
    )

    loads = aero_loads(
        cfg,
        vel_body - wind_uvw,
        omega_body - wind_omega,
        altitude[0],
        control,
        d_lef[0],
        coefficient_scale,
    )

    fr.output("force_body", loads.force_body, dim=(3,), unit="N")
    fr.output("moment_body", loads.moment_body, dim=(3,), unit="N*m")
    fr.output("coefficients", loads.coefficients, dim=(6,))
    fr.output("mach", fr.math.vector([loads.mach]), dim=(1,))
    fr.output("qbar_pa", fr.math.vector([loads.qbar_pa]), dim=(1,), unit="Pa")
    fr.output("ps_pa", fr.math.vector([loads.ps_pa]), dim=(1,), unit="Pa")
    fr.output("tas", fr.math.vector([loads.tas]), dim=(1,), unit="m/s")
    fr.output("alpha", fr.math.vector([loads.alpha]), dim=(1,), unit="rad")
    fr.output("beta", fr.math.vector([loads.beta]), dim=(1,), unit="rad")
    fr.output(
        "alpha_deg",
        fr.math.vector([fr.math.degrees(loads.alpha)]),
        dim=(1,),
        unit="deg",
    )
    fr.output(
        "beta_deg", fr.math.vector([fr.math.degrees(loads.beta)]), dim=(1,), unit="deg"
    )
