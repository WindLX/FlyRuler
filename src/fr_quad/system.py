"""Quadrotor System builder (Signal-first API)."""

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.physics import (
    ConstantGravity,
    RigidBody6DOF,
)
from fly_ruler_std.libs.rotation import conjugate, rotate_vector

from fr_quad.blocks import QuadRotorAerodynamics, QuadRotorConfig, QuadRotorMotor

_DEFAULT_CONFIG = QuadRotorConfig()


@fr.system
def QuadSystem(cfg: QuadRotorConfig = _DEFAULT_CONFIG):
    """Build a quadcopter system.

    Topology::

        motor_cmds → QuadRotorMotor → QuadRotorAerodynamics → force_body
                                                            → moment_body
        RigidBody6DOF ← TotalForce(force_body + gravity_force)
                      ← moment_body
        ConstantGravity → GravityForce → gravity_force_body
    """
    motor_cmds = fr.input(
        "motor_cmds", (4,), description="Normalized motor commands [-1,1]"
    )

    # 6-DOF rigid body
    rb = RigidBody6DOF(name="rb")

    # Motor dynamics
    rotor = QuadRotorMotor(cfg, name="rotor")

    # Aerodynamic force/moment
    aero = QuadRotorAerodynamics(cfg, name="aero")

    # Gravity: ConstantGravity outputs force (N) in NED frame,
    # already multiplied by mass. The mass config must match
    # RigidBody6DOF's mass for consistency.
    gravity = ConstantGravity(name="gravity")

    # Rotate gravity force from NED to body frame only (no mass multiplication —
    # ConstantGravity already includes mass).
    g_body = rotate_vector(conjugate(rb.quat_out), gravity.g_ned)

    # Force sum block
    force_sum = aero.force_body + g_body

    # Connections
    motor_cmds >> rotor.motor_cmds

    rotor.motor_rpms_out >> aero.motor_rpms
    rb.vel_body_out >> aero.vel_body

    force_sum >> rb.force_body
    aero.moment_body >> rb.moment_body

    fr.export(
        pos_ned=rb.pos_ned_out,
        vel_body=rb.vel_body_out,
        vel_ned=rb.velocity_ned,
        quat=rb.quat_out,
        omega_body=rb.omega_body_out,
        euler=rb.euler_angles,
        rpm=rotor.motor_rpms_out,
    )


def build_initial_state(
    model: fr.CompiledModel, cfg: QuadRotorConfig = _DEFAULT_CONFIG
):
    """Build initial continuous state vector."""
    return model.x.build(
        {
            "pos_ned": np.zeros(3),
            "vel_body": np.zeros(3),
            "quat": np.array([1.0, 0.0, 0.0, 0.0]),
            "omega_body": np.zeros(3),
            "motor_rpms": np.full(4, cfg.initial_rpm, dtype=np.float64),
        }
    )
