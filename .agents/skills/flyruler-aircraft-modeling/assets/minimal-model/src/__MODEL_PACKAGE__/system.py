"""__MODEL_TITLE__ FlyRuler 顶层系统装配。"""

from __future__ import annotations

import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core.runtime import NumpyArray, RuntimeInstance
from fly_ruler_std.blocks.physics import (
    ConstantGravity,
    ConstantGravityConfig,
    RigidBody6DOFConfig,
    RigidBody6DOFQuaternion,
)

from .blocks import Propulsion, PropulsionConfig
from .config import AircraftConfig


@fr.system(config=AircraftConfig)
def AircraftSystem(cfg: AircraftConfig) -> None:
    """装配推进、重力与六自由度刚体运动方程。"""

    throttle = fr.input("throttle", (1,), description="归一化油门命令 [0, 1]")
    propulsion = Propulsion(
        "propulsion",
        PropulsionConfig(
            max_thrust_n=cfg.max_thrust_n,
            time_constant_s=cfg.propulsion_time_constant_s,
        ),
    )
    eom = RigidBody6DOFQuaternion(
        "eom",
        RigidBody6DOFConfig(
            enable_geodetic_output=False,
            mass=cfg.mass_kg,
            inertia=cfg.inertia_kg_m2,
            inertia_inv=cfg.inertia_inv_kg_m2,
        ),
    )
    gravity = ConstantGravity(
        "gravity",
        ConstantGravityConfig(
            g0=9.80665,
            enable_external_mass=False,
            mass=[cfg.mass_kg],
        ),
    )

    throttle >> propulsion.throttle
    gravity_body = eom.DCM.T @ gravity.g_ned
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


def build_initial_state(
    model: RuntimeInstance[NumpyArray],
) -> np.ndarray:
    """使用完整路径构造水平、静止的初始状态。"""

    return model.x.build(
        {
            "Root.eom::pos_ned": np.zeros(3),
            "Root.eom::vel_body": np.zeros(3),
            "Root.eom::quat": np.array([1.0, 0.0, 0.0, 0.0]),
            "Root.eom::omega_body": np.zeros(3),
            "Root.propulsion::thrust_fraction": np.zeros(1),
        }
    )
