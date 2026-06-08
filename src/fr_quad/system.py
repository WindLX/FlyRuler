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
    rb = RigidBody6DOF(key="rb")

    # Motor dynamics
    rotor = QuadRotorMotor(cfg, key="rotor")

    # Aerodynamic force/moment
    aero = QuadRotorAerodynamics(cfg, key="aero")

    # Gravity: ConstantGravity outputs force (N) in NED frame,
    # already multiplied by mass. The mass config must match
    # RigidBody6DOF's mass for consistency.
    gravity = ConstantGravity(key="gravity")

    # Rotate gravity force from NED to body frame only (no mass multiplication —
    # ConstantGravity already includes mass).
    @fr.block
    def _GravityForce():
        """Rotate gravity force from NED to body frame."""
        g_ned = fr.input("g_ned", (3,), description="Gravity force in NED (N)")
        quat = fr.input("quat", (4,), description="Body->NED quaternion")
        q_nb = conjugate(quat)
        g_body = rotate_vector(q_nb, g_ned)
        fr.output(
            "force_body",
            g_body,
            dim=(3,),
            description="Gravity force in body frame (N)",
        )

    grav_force = _GravityForce(key="grav_force")
    fr.connect(gravity.g_ned, grav_force.g_ned)
    fr.connect(rb.quat_out, grav_force.quat)

    # Force sum block
    @fr.block
    def _ForceSum():
        fa = fr.input("fa", (3,))
        fb = fr.input("fb", (3,))
        fr.output("total", fa + fb, dim=(3,))

    force_sum = _ForceSum(key="force_sum")
    fr.connect(aero.force_body, force_sum.fa)
    fr.connect(grav_force.force_body, force_sum.fb)
    fr.connect(force_sum.total, rb.force_body)

    # Connections
    fr.connect(motor_cmds, rotor.motor_cmds)
    fr.connect(rotor.motor_rpms_out, aero.motor_rpms)
    fr.connect(rb.vel_body_out, aero.vel_body)
    fr.connect(aero.moment_body, rb.moment_body)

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
