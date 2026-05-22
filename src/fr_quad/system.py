"""Quadrotor System builder."""

from __future__ import annotations

from typing import Any, Type

import numpy as np
from fly_ruler_core import CompiledModel, System
from fly_ruler_std.blocks.physics import ConstantGravity, RigidBody6DOF

from fr_quad.blocks import (
    BodyForceSum,
    GravityForce,
    QuadRotorAerodynamics,
    QuadRotorConfig,
    QuadRotorMotor,
)


def build_quad_system(
    backend: Type[Any],
    rotor_config: QuadRotorConfig,
    name: str = "quadcopter",
) -> System[Any]:
    """Build a quadcopter :class:`System`.

    The topology is::

        motor_cmds -> QuadRotorMotor -> QuadRotorAerodynamics -> moment_body
                                             |                    -> RigidBody6DOF
        ConstantGravity -> GravityForce -----+-> BodyForceSum -> force_body
        RigidBody6DOF.vel_body_out  -> QuadRotorAerodynamics.vel_body
        RigidBody6DOF.quat_out      -> GravityForce.quat

    Args:
        backend: Math backend class (e.g. ``NumpyBackend``, ``CasADiBackend``).
        rotor_config: Configuration for the :class:`QuadRotorMotor` block.
        name: System name.

    Returns:
        A :class:`System` ready for compilation.
    """
    system = System(backend, name=name)

    # --- Rigid body (6-DOF) ---
    rb = system.add_block(
        RigidBody6DOF,
        name="rigid_body",
        config=RigidBody6DOF.Config(enable_external_mass=False),
    )

    # --- Rotor motor dynamics ---
    rotor = system.add_block(
        QuadRotorMotor,
        name="rotor",
        config=rotor_config,
    )

    # --- Aerodynamic force / moment ---
    aero = system.add_block(
        QuadRotorAerodynamics,
        name="aerodynamics",
        config=rotor_config,
    )

    # --- Gravity force ---
    gravity = system.add_block(ConstantGravity, name="gravity")
    gravity_force = system.add_block(GravityForce, name="gravity_force")
    force_sum = system.add_block(BodyForceSum, name="body_force_sum")

    # --- Connections ---
    system.wire(
        # Motor RPMs drive the aerodynamic lookup.
        rotor.motor_rpms_out >> aero.motor_rpms,
        # Body velocity feedback for drag computation.
        rb.vel_body_out >> aero.vel_body,
        # Gravity is produced in NED and converted to a body-frame force.
        gravity.g_ned >> gravity_force.g_ned,
        rb.quat_out >> gravity_force.quat,
        # Total body-frame force and moment -> rigid body.
        aero.force_body >> force_sum.force_a,
        gravity_force.force_body >> force_sum.force_b,
        force_sum.force_body >> rb.force_body,
        aero.moment_body >> rb.moment_body,
    )

    # --- Expose system ports ---
    system.expose_input("motor_cmds", rotor.motor_cmds)

    system.expose_output("pos_ned", rb.pos_ned_out)
    system.expose_output("vel_body", rb.vel_body_out)
    system.expose_output("vel_ned", rb.velocity_ned)
    system.expose_output("quat", rb.quat_out)
    system.expose_output("omega_body", rb.omega_body_out)
    system.expose_output("euler", rb.euler_angles)
    system.expose_output("rpm", rotor.motor_rpms_out)

    system.interface.alias("motor_cmds", system.motor_cmds)
    system.interface.alias("pos_ned", system.pos_ned, rb.pos_ned)
    system.interface.alias("vel_body", system.vel_body, rb.vel_body)
    system.interface.alias("vel_ned", system.vel_ned)
    system.interface.alias("quat", system.quat, rb.quat)
    system.interface.alias("omega_body", system.omega_body, rb.omega_body)
    system.interface.alias("euler", system.euler)
    system.interface.alias("rpm", system.rpm)
    system.interface.alias("motor_rpms", rotor.motor_rpms)
    system.interface.alias("mass", rb.mass, gravity_force.mass)
    system.interface.alias("inertia", rb.inertia)
    system.interface.alias("inertia_inv", rb.inertia_inv)
    system.interface.alias("ref_lla", rb.ref_lla)

    return system


def build_initial_state(
    model: CompiledModel[Any],
    system: System[Any],
    rotor_config: QuadRotorConfig,
) -> Any:
    """Build the initial continuous state vector for :meth:`CompiledModel.build_x`.

    Args:
        model: A compiled model from :func:`build_quad_system`.
        system: The :class:`System` used to compile *model*.
        rotor_config: Rotor configuration (used for initial RPM).

    Returns:
        Flat continuous state vector compatible with the model backend.
    """
    state_values: dict[str, np.ndarray] = {
        "pos_ned": np.zeros(3),
        "vel_body": np.zeros(3),
        "quat": np.array([1.0, 0.0, 0.0, 0.0]),
        "omega_body": np.zeros(3),
        "motor_rpms": np.full(4, rotor_config.initial_rpm, dtype=np.float64),
    }

    return model.x.build(state_values)
