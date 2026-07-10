"""Top-level __MODEL_TITLE__ FlyRuler system."""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.blocks.physics import (
    ConstantGravity,
    ConstantGravityConfig,
    RigidBody6DOF,
    RigidBody6DOFConfig,
)
from fly_ruler_std.libs.rotation import conjugate, rotate_vector

from .blocks import Propulsion, PropulsionConfig
from .config import AircraftConfig

_DEFAULT_CONFIG = AircraftConfig()


@fr.system
def AircraftSystem(cfg: AircraftConfig = _DEFAULT_CONFIG) -> None:
    """Build the baseline aircraft with propulsion, gravity, and 6-DOF EOM."""

    throttle = fr.input("throttle", (1,), description="Normalized throttle [0, 1]")
    propulsion = Propulsion(
        PropulsionConfig(
            max_thrust_n=cfg.max_thrust_n,
            time_constant_s=cfg.propulsion_time_constant_s,
        ),
        name="propulsion",
    )
    eom = RigidBody6DOF(
        RigidBody6DOFConfig(
            enable_geodetic_output=False,
            mass=cfg.mass_kg,
            inertia=cfg.inertia_kg_m2,
            inertia_inv=cfg.inertia_inv_kg_m2,
        ),
        name="eom",
    )
    gravity = ConstantGravity(
        ConstantGravityConfig(
            g0=9.80665,
            enable_external_mass=False,
            mass=[cfg.mass_kg],
        ),
        name="gravity",
    )

    throttle >> propulsion.throttle
    gravity_body = rotate_vector(conjugate(eom.quat_out), gravity.g_ned)
    (propulsion.force_body + gravity_body) >> eom.force_body
    fr.math.vector([0.0, 0.0, 0.0]) >> eom.moment_body

    fr.export(
        pos_ned=eom.pos_ned_out,
        vel_body=eom.vel_body_out,
        vel_ned=eom.velocity_ned,
        quat=eom.quat_out,
        omega_body=eom.omega_body_out,
        force_propulsion=propulsion.force_body,
        force_gravity=gravity_body,
    )


def build_initial_state(model: fr.CompiledModel, cfg: AircraftConfig = _DEFAULT_CONFIG):
    """Build a level, stationary initial state using full FlyRuler paths."""

    return model.x.build(
        {
            "Root.eom::pos_ned": np.zeros(3),
            "Root.eom::vel_body": np.zeros(3),
            "Root.eom::quat": np.array([1.0, 0.0, 0.0, 0.0]),
            "Root.eom::omega_body": np.zeros(3),
            "Root.propulsion::thrust_fraction": np.zeros(1),
        }
    )
