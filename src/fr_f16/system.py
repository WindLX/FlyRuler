"""Public F-16 system composed from FlyRuler SI blocks."""

from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.physics import RigidBody6DOF, RigidBody6DOFConfig

from .blocks import F16Actuator, F16Aero, LeadingEdgeFlap
from .config import F16Config
from .model import initial_lef

_DEFAULT_CONFIG = F16Config.default()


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
    lef = LeadingEdgeFlap(name="lef")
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
    lef = initial_lef(float(-pos[2]), tas, alpha)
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
