"""Top-level SI F-16 plant wiring in NED navigation and FRD body axes.

The scalar-first quaternion represents body attitude relative to NED. HIFI
aerodynamics consume air-relative velocity/rates; std owns wind shaping and
rigid-body equations, while model-specific blocks own F-16 tables, actuators,
mass uncertainty, propulsion and the documented sensor vector.
"""

from __future__ import annotations

from typing import Any, cast

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.physics import (
    GroundContact,
    RigidBody6DOFConfig,
    RigidBody6DOFQuaternion,
    solve_static_ground_pose,
)
from fly_ruler_std.libs.units import Angle, Length, Speed

from .blocks import (
    F16Actuator,
    F16Aero,
    F16Mass,
    F16Propulsion,
    F16Sensor,
    F16Wind,
    LeadingEdgeFlap,
)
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
    return qbar, 1715.0 * rho * temp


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
    """Assemble the complete F-16 plant, disturbances and observations.

    ``u`` is ``[thrust_N, elevator_rad, aileron_rad, rudder_rad]``. ``d`` is
    the four-channel Dryden white-noise excitation and ``n`` is standardized
    noise for the fixed 23-channel ``clean_y/y`` sensor layout.
    """

    u = fr.input(
        "u",
        (4,),
        description="Command [thrust_N, elevator_rad, aileron_rad, rudder_rad]",
    )
    d = fr.input("d", (4,), description="Dryden white-noise inputs [nu, nv, nw, np]")
    n = fr.input(
        "n", (23,), description="Standardized noise for the 23-channel sensor layout"
    )

    actuator = F16Actuator(cfg.limits, name="actuator")
    wind = cast(Any, F16Wind(cfg, name="wind"))
    mass = F16Mass(cfg, name="mass")
    aero = F16Aero(cfg, name="aero")
    propulsion = F16Propulsion(cfg.uncertainty, name="propulsion")
    lef = LeadingEdgeFlap(cfg, name="lef")
    eom = RigidBody6DOFQuaternion(
        RigidBody6DOFConfig(
            enable_geodetic_output=False,
            enable_external_mass=True,
        ),
        name="eom",
    )
    sensor = F16Sensor(cfg.sensor_noise, name="sensor")

    u >> actuator.command
    d >> wind.noise

    altitude = fr.math.vector([-eom.pos_ned_out[2]])
    altitude >> wind.altitude
    eom.vel_body_out >> wind.velocity
    eom.DCM >> wind.dcm

    # Aero forms air-relative velocity and rates inside one semantic block. This
    # also keeps subsystem output dimensions explicit at the connection boundary.
    eom.vel_body_out >> aero.vel_body
    eom.omega_body_out >> aero.omega_body
    wind.uvw >> aero.wind_uvw
    wind.omega >> aero.wind_omega
    altitude >> aero.altitude
    actuator.position_out >> aero.control
    lef.lef_out >> aero.d_lef

    altitude >> lef.altitude
    aero.tas >> lef.velocity
    aero.alpha >> lef.alpha

    actuator.position_out[0:1] >> propulsion.thrust
    mass.mass >> eom.mass
    mass.inertia >> eom.inertia
    mass.inertia_inv >> eom.inertia_inv

    # Gravity is positive Down in NED and must be rotated into FRD before it is
    # combined with aero and propulsion loads accepted by the rigid body.
    gravity_ned = fr.math.vector([0.0, 0.0, mass.mass[0] * 9.80665])
    gravity_body = eom.DCM.T @ gravity_ned
    if cfg.ground.enabled:
        ground = cast(fr.SubsystemHandle, GroundContact(cfg.ground, name="ground"))
        eom.pos_ned_out >> ground.position
        eom.vel_body_out >> ground.velocity_body
        eom.DCM >> ground.dcm
        eom.omega_body_out >> ground.omega_body
        ground_force_body = ground.force_body
        ground_moment_body = ground.moment_body
        total_force = (
            aero.force_body + propulsion.force_body + ground_force_body + gravity_body
        )
        total_moment = aero.moment_body + ground_moment_body
        non_gravitational_force = (
            aero.force_body + propulsion.force_body + ground_force_body
        )
    else:
        total_force = aero.force_body + propulsion.force_body + gravity_body
        total_moment = aero.moment_body
        non_gravitational_force = aero.force_body + propulsion.force_body
    total_force >> eom.force_body
    total_moment >> eom.moment_body

    # Accelerometers measure non-gravitational specific force. Wind affects it
    # through aerodynamic load but gravity itself is intentionally excluded.
    specific_force_body = non_gravitational_force / mass.mass
    eom.pos_ned_out >> sensor.position
    eom.velocity_ned >> sensor.velocity
    eom.euler_angles >> sensor.euler
    eom.omega_body_out >> sensor.gyro
    specific_force_body >> sensor.specific_force
    aero.alpha >> sensor.alpha
    aero.beta >> sensor.beta
    aero.tas >> sensor.tas
    aero.qbar_pa >> sensor.qbar
    actuator.position_out >> sensor.control
    n >> sensor.noise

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
        mass=mass.mass,
        inertia=mass.inertia,
        wind_uvw=wind.uvw,
        wind_omega=wind.omega,
        wind_steady=wind.steady,
        wind_gust=wind.gust,
        specific_force_body=specific_force_body,
        clean_y=sensor.clean_y,
        y=sensor.measurement,
        force_aero=aero.force_body,
        moment_aero=aero.moment_body,
        thrust_force=propulsion.force_body,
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
    if cfg.ground.enabled:
        fr.export(
            ground_force_body=ground_force_body,
            ground_moment_body=ground_moment_body,
            ground_penetrations=ground.penetrations,
            ground_normal_forces=ground.normal_forces,
            ground_longitudinal_forces=ground.longitudinal_forces,
            ground_lateral_forces=ground.lateral_forces,
            ground_contact_count=ground.contact_count,
        )


def build_initial_state(
    model: fr.CompiledModel[Any],
    cfg: F16Config = _DEFAULT_CONFIG,
) -> np.ndarray:
    """Build the 27-element nominal state using complete variable paths."""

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
                "Root.wind.dryden::u_gw": np.zeros(1),
                "Root.wind.dryden::v_gw": np.zeros(2),
                "Root.wind.dryden::w_gw": np.zeros(2),
                "Root.wind.dryden::p_gw": np.zeros(1),
                "Root.wind.dryden::q_gw": np.zeros(1),
                "Root.wind.dryden::r_gw": np.zeros(1),
            }
        ),
        dtype=float,
    )


def build_input(
    model: fr.CompiledModel[Any],
    command: list[float] | np.ndarray | None = None,
    *,
    dryden_noise: list[float] | np.ndarray | None = None,
    sensor_noise: list[float] | np.ndarray | None = None,
) -> np.ndarray:
    """Build the complete ``u/d/n`` vector with deterministic zero defaults."""

    if command is None:
        command = _DEFAULT_CONFIG.initial.control
    return np.asarray(
        model.u.build(
            {
                "Root::u": np.asarray(command, dtype=float),
                "Root::d": np.zeros(4)
                if dryden_noise is None
                else np.asarray(dryden_noise, dtype=float),
                "Root::n": np.zeros(23)
                if sensor_noise is None
                else np.asarray(sensor_noise, dtype=float),
            }
        ),
        dtype=float,
    )


def build_ground_initial_state(
    model: fr.CompiledModel[Any],
    cfg: F16Config,
    *,
    forward_speed_mps: float = 0.0,
    altitude_agl_m: float = 0.0,
    sink_rate_mps: float = 0.0,
) -> np.ndarray:
    """Build a runway-relative state for ground roll or touchdown.

    ``forward_speed_mps`` is horizontal speed along NED North and
    ``sink_rate_mps`` is positive NED Down speed. They are rotated into FRD
    before populating the rigid-body state, so a pitched ground attitude does
    not create an unintended climb or sink rate.
    """

    if not np.isfinite(forward_speed_mps) or forward_speed_mps < 0.0:
        raise ValueError("forward_speed_mps must be finite and nonnegative")
    if not np.isfinite(altitude_agl_m) or altitude_agl_m < 0.0:
        raise ValueError("altitude_agl_m must be finite and nonnegative")
    if not np.isfinite(sink_rate_mps) or sink_rate_mps < 0.0:
        raise ValueError("sink_rate_mps must be finite and nonnegative")
    weight = cfg.constants.mass * 9.80665
    down, roll, pitch = solve_static_ground_pose(cfg.ground, weight)
    down -= altitude_agl_m
    roll_half = roll * 0.5
    pitch_half = pitch * 0.5
    quat = np.array(
        [
            np.cos(roll_half) * np.cos(pitch_half),
            np.sin(roll_half) * np.cos(pitch_half),
            np.cos(roll_half) * np.sin(pitch_half),
            -np.sin(roll_half) * np.sin(pitch_half),
        ]
    )
    cr, sr = np.cos(roll), np.sin(roll)
    cp, sp = np.cos(pitch), np.sin(pitch)
    dcm = np.array(
        [
            [cp, sr * sp, cr * sp],
            [0.0, cr, -sr],
            [-sp, sr * cp, cr * cp],
        ]
    )
    velocity_body = dcm.T @ np.array([forward_speed_mps, 0.0, sink_rate_mps])
    lef = initial_lef(-down, forward_speed_mps, 0.0, cfg.atmosphere)
    return np.asarray(
        model.x.build(
            {
                "Root.eom::pos_ned": np.array([0.0, 0.0, down]),
                "Root.eom::vel_body": velocity_body,
                "Root.eom::quat": quat,
                "Root.eom::omega_body": np.zeros(3),
                "Root.actuator::position": np.asarray(cfg.initial.control, dtype=float),
                "Root.lef::lef": np.array([lef]),
                "Root.lef::feedback_state": np.zeros(1),
                "Root.wind.dryden::u_gw": np.zeros(1),
                "Root.wind.dryden::v_gw": np.zeros(2),
                "Root.wind.dryden::w_gw": np.zeros(2),
                "Root.wind.dryden::p_gw": np.zeros(1),
                "Root.wind.dryden::q_gw": np.zeros(1),
                "Root.wind.dryden::r_gw": np.zeros(1),
            }
        ),
        dtype=float,
    )
