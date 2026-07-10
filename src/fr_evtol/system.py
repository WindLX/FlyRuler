"""eVTOL system model."""

from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.physics import RigidBody6DOF, RigidBody6DOFConfig
from fly_ruler_std.libs.units import Angle, Length, Speed

from .blocks import eVTOLActuator
from .config import eVTOLConfig

_DEFAULT_CONFIG = eVTOLConfig.default()


@fr.system
def eVTOLSystem(config: eVTOLConfig = _DEFAULT_CONFIG) -> None:
    """eVTOL system model."""

    u = fr.input(
        "u",
        dim=(4,),
        description="Control input: [thrust_N, ele_rad, ail_rad, rud_rad]",
    )

    # Create the actuator block
    actuator = eVTOLActuator(config.control_limits, name="actuator")

    # Create the rigid body 6DOF block
    eom = RigidBody6DOF(
        RigidBody6DOFConfig(
            mass=config.plant.mass,
            inertia=config.plant.inertia,
            inertia_inv=config.plant.inertia_inv,
            cg_position=[config.plant.x_cg, 0.0, 0.0],
            initial_position=config.initial.pos_ned,
            initial_velocity=config.initial.vel_body,
            initial_attitude=config.initial.att_quat,
            initial_angular_velocity=config.initial.ang_vel_body,
        ),
        name="eom",
    )

    # Connect the actuator outputs to the rigid body inputs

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
    )
