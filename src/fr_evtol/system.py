"""eVTOL system model."""

from __future__ import annotations

import fly_ruler_core as fr
from fly_ruler_std.blocks.physics import RigidBody6DOFConfig, RigidBody6DOFQuaternion

from .blocks import eVTOLActuator
from .config import eVTOLConfig

_DEFAULT_CONFIG = eVTOLConfig.default()


@fr.system
def eVTOLSystem(config: eVTOLConfig = _DEFAULT_CONFIG) -> None:
    """eVTOL system model."""

    _u = fr.input(
        "u",
        dim=(4,),
        description="Control input: [thrust_N, ele_rad, ail_rad, rud_rad]",
    )

    # Create the actuator block
    actuator = eVTOLActuator(config.limits, name="actuator")

    # Create the rigid body 6DOF block
    eom = RigidBody6DOFQuaternion(
        RigidBody6DOFConfig(
            enable_geodetic_output=False,
            mass=config.constants.mass,
            inertia=config.constants.inertia,
            inertia_inv=config.constants.inertia_inv,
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
