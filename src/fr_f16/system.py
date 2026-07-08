"""Public F-16 system composed from FlyRuler SI blocks."""

from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.physics import RigidBody6DOF, RigidBody6DOFConfig
from fly_ruler_std.libs.units import Angle, Length, Speed

from .blocks import F16Actuator, F16Aero, LeadingEdgeFlap
from .config import F16AtmosphereModel, F16Config

_DEFAULT_CONFIG = F16Config.default()


def _pyf16_qbar_ps(altitude_m: float, tas_mps: float) -> tuple[float, float]:
    """Return qbar and static pressure in consistent pyf16 psf units."""

    altitude_ft = Length.m_to_ft(altitude_m)
    velocity_fps = Speed.mps_to_fps(tas_mps)
    rho0 = 2.377e-3
    tfac = 1.0 - 0.703e-5 * altitude_ft
    temp = 390.0 if altitude_ft >= 35000.0 else 519.0 * tfac
    rho = rho0 * tfac**4.14
    qbar = 0.5 * rho * velocity_fps**2
    ps_raw = 1715.0 * rho * temp
    ps = 1715.0 if abs(ps_raw) < 1.0e-6 else ps_raw
    return qbar, ps


def _atmos76_qbar_ps(altitude_m: float, tas_mps: float) -> tuple[float, float]:
    """Return qbar and static pressure in consistent SI units."""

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
    """Compute steady leading-edge flap angle in radians."""

    if atmosphere == "pyf16":
        qbar, ps = _pyf16_qbar_ps(altitude_m, tas_mps)
    elif atmosphere == "atmos76":
        qbar, ps = _atmos76_qbar_ps(altitude_m, tas_mps)
    else:
        raise ValueError(f"unsupported F-16 atmosphere model: {atmosphere}")

    lef_deg = 1.38 * (alpha_rad * Angle.RAD_TO_DEG) - 9.05 * qbar / ps + 1.45
    return float(np.clip(lef_deg, 0.0, 25.0) * Angle.DEG_TO_RAD)


@fr.system
def F16System(cfg: F16Config = _DEFAULT_CONFIG) -> None:
    """Build the SI + quaternion F-16 model."""

    u = fr.input(
        "u",
        (4,),
        description="Command [thrust_N, elevator_rad, aileron_rad, rudder_rad]",
    )

    actuator = F16Actuator(cfg.limits, name="actuator")
    aero = F16Aero(cfg, name="aero")
    lef = LeadingEdgeFlap(cfg, name="lef")
    eom = RigidBody6DOF(
        RigidBody6DOFConfig(
            enable_geodetic_output=False,
            mass=cfg.constants.mass,
            inertia=cfg.constants.inertia,
            inertia_inv=cfg.constants.inertia_inv,
        ),
        name="eom",
    )

    u >> actuator.command

    altitude = fr.math.vector([-eom.pos_ned_out[2]])
    eom.vel_body_out >> aero.vel_body
    eom.omega_body_out >> aero.omega_body
    altitude >> aero.altitude
    actuator.position_out >> aero.control
    lef.lef_out >> aero.d_lef

    altitude >> lef.altitude
    aero.tas >> lef.velocity
    aero.alpha >> lef.alpha

    thrust_force = fr.math.vector([actuator.position_out[0], 0.0, 0.0])
    gravity_ned = fr.math.vector([0.0, 0.0, cfg.constants.mass * 9.80665])
    gravity_body = eom.DCM.T @ gravity_ned
    total_force = aero.force_body + thrust_force + gravity_body
    total_moment = aero.moment_body
    total_force >> eom.force_body
    total_moment >> eom.moment_body

    fr.export(
        pos_ned=eom.pos_ned_out,
        vel_body=eom.vel_body_out,
        vel_ned=eom.velocity_ned,
        quat=eom.quat_out,
        omega_body=eom.omega_body_out,
        euler=eom.euler_angles,
        control_actual=actuator.position_out,
        control_actual_deg=fr.math.vector(
            [
                actuator.position_out[0],
                fr.math.degrees(actuator.position_out[1]),
                fr.math.degrees(actuator.position_out[2]),
                fr.math.degrees(actuator.position_out[3]),
            ]
        ),
        d_lef=lef.lef_out,
        d_lef_deg=lef.lef_deg,
        force_aero=aero.force_body,
        moment_aero=aero.moment_body,
        thrust_force=thrust_force,
        force_gravity=gravity_body,
        force_total=total_force,
        moment_total=total_moment,
        coefficients=aero.coefficients,
        mach=aero.mach,
        qbar_pa=aero.qbar_pa,
        ps_pa=aero.ps_pa,
        tas=aero.tas,
        alpha=aero.alpha,
        beta=aero.beta,
        alpha_deg=aero.alpha_deg,
        beta_deg=aero.beta_deg,
        altitude=altitude,
    )


def build_initial_state(
    model: fr.CompiledModel[Any],
    cfg: F16Config = _DEFAULT_CONFIG,
) -> np.ndarray:
    """Build the default SI FlyRuler state vector."""

    pos = np.asarray(cfg.initial.pos_ned, dtype=np.float64)
    vel = np.asarray(cfg.initial.vel_body, dtype=np.float64)
    quat = np.asarray(cfg.initial.quat, dtype=np.float64)
    omega = np.asarray(cfg.initial.omega_body, dtype=np.float64)
    control = np.asarray(cfg.initial.control, dtype=np.float64)
    tas = float(np.linalg.norm(vel))
    alpha = float(np.arctan2(vel[2], vel[0]))
    lef = initial_lef(float(-pos[2]), tas, alpha, cfg.atmosphere)
    return np.asarray(
        model.x.build(
            {
                "Root.eom::pos_ned": pos,
                "Root.eom::vel_body": vel,
                "Root.eom::quat": quat,
                "Root.eom::omega_body": omega,
                "Root.actuator::position": control,
                "Root.lef::lef": np.array([lef]),
                "Root.lef::feedback_state": np.array([-np.degrees(alpha)]),
            }
        ),
        dtype=float,
    )


def build_input(
    model: fr.CompiledModel[Any],
    command: list[float] | np.ndarray | None = None,
) -> np.ndarray:
    """Build an SI command vector for the F-16 system."""

    if command is None:
        command = _DEFAULT_CONFIG.initial.control
    return np.asarray(
        model.u.build({"Root::u": np.asarray(command, dtype=float)}), dtype=float
    )
