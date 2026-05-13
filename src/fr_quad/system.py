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
    # Motor RPMs drive the aerodynamic lookup.
    system.connect(rotor.outputs["motor_rpms_out"], aero.inputs["motor_rpms"])

    # Body velocity feedback for drag computation
    system.connect(rb.outputs["vel_body_out"], aero.inputs["vel_body"])

    # Gravity is produced in NED and converted to a body-frame force.
    system.connect(gravity.outputs["g_ned"], gravity_force.inputs["g_ned"])
    system.connect(rb.outputs["quat_out"], gravity_force.inputs["quat"])

    # Total body-frame force and moment -> rigid body
    system.connect(aero.outputs["force_body"], force_sum.inputs["force_a"])
    system.connect(gravity_force.outputs["force_body"], force_sum.inputs["force_b"])
    system.connect(force_sum.outputs["force_body"], rb.inputs["force_body"])
    system.connect(aero.outputs["moment_body"], rb.inputs["moment_body"])

    # --- Expose system ports ---
    system.expose_input("motor_cmds", rotor.inputs["motor_cmds"])

    system.expose_output("pos_ned", rb.outputs["pos_ned_out"])
    system.expose_output("vel_body", rb.outputs["vel_body_out"])
    system.expose_output("vel_ned", rb.outputs["velocity_ned"])
    system.expose_output("quat", rb.outputs["quat_out"])
    system.expose_output("omega_body", rb.outputs["omega_body_out"])
    system.expose_output("euler", rb.outputs["euler_angles"])
    system.expose_output("rpm", rotor.outputs["motor_rpms_out"])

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
    rb = system.blocks["rigid_body"]
    rotor = system.blocks["rotor"]

    state_values: dict[str, np.ndarray] = {
        rb.states["pos_ned"].path: np.zeros(3),
        rb.states["vel_body"].path: np.zeros(3),
        rb.states["quat"].path: np.array([1.0, 0.0, 0.0, 0.0]),
        rb.states["omega_body"].path: np.zeros(3),
        rotor.states["motor_rpms"].path: np.full(
            4, rotor_config.initial_rpm, dtype=np.float64
        ),
    }

    return model.build_x(state_values)
