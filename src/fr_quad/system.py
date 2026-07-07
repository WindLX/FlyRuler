"""Quadrotor System builder (Signal-first API)."""

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.physics import (
    ConstantGravity,
    ConstantGravityConfig,
    RigidBody6DOF,
    RigidBody6DOFConfig,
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
        ConstantGravity → rotate NED→body → gravity_force_body
    """
    motor_cmds = fr.input(
        "motor_cmds", (4,), description="Normalized motor commands [-1,1]"
    )

    # 6-DOF rigid body
    rb = RigidBody6DOF(
        name="rb",
        cfg=RigidBody6DOFConfig(
            enable_geodetic_output=False,
            mass=cfg.mass,
            inertia=cfg.inertia,
            inertia_inv=cfg.inertia_inv,
        ),
    )

    # Motor dynamics
    rotor = QuadRotorMotor(cfg, name="rotor")

    # Aerodynamic force/moment
    aero = QuadRotorAerodynamics(cfg, name="aero")

    # Gravity: ConstantGravity outputs force (N) in NED frame,
    # already multiplied by mass. The mass config must match
    # RigidBody6DOF's mass for consistency.
    gravity = ConstantGravity(
        ConstantGravityConfig(
            g0=9.80665,
            enable_external_mass=False,
            mass=[cfg.mass],
        ),
        name="gravity",
    )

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
            "Root.rb::pos_ned": np.zeros(3),
            "Root.rb::vel_body": np.zeros(3),
            "Root.rb::quat": np.array([1.0, 0.0, 0.0, 0.0]),
            "Root.rb::omega_body": np.zeros(3),
            "Root.rotor::motor_rpms": np.full(4, cfg.initial_rpm, dtype=np.float64),
        }
    )
