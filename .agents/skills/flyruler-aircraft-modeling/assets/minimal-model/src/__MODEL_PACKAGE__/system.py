"""系统装配：推进与 NED 重力合成 BODY 载荷后连接 std 刚体。"""

import fly_ruler_core as fr
from fly_ruler_std.blocks.physics import (
    ConstantGravity,
    ConstantGravityConfig,
    RigidBody6DOFConfig,
    RigidBody6DOFQuaternion,
)

from .components import MassProperties, Propulsion
from .config import AircraftConfig

__all__ = ["AircraftSystem"]


@fr.system(config=AircraftConfig)
def AircraftSystem(cfg: AircraftConfig) -> None:
    """装配无气动的刚体基线；y 为位置/导航速度/四元数/机体系角速度。"""
    throttle = fr.input("throttle", (1,), description="归一化油门 [0,1]")
    propulsion = Propulsion("propulsion", cfg.propulsion)
    mass = MassProperties("mass", cfg.body)
    eom = RigidBody6DOFQuaternion(
        "eom",
        RigidBody6DOFConfig(enable_external_mass=True, enable_geodetic_output=False),
    )
    mass.mass >> eom.mass
    mass.inertia >> eom.inertia
    mass.inertia_inv >> eom.inertia_inv
    gravity = ConstantGravity(
        "gravity",
        ConstantGravityConfig(g0=9.80665, enable_external_mass=True),
    )
    mass.mass >> gravity.mass
    throttle >> propulsion.throttle
    gravity_body = eom.DCM.T @ gravity.g_ned
    (propulsion.force_body + gravity_body) >> eom.force_body
    fr.math.vector([0.0, 0.0, 0.0]) >> eom.moment_body
    fr.export(
        y=fr.math.concatenate(
            [eom.pos_ned_out, eom.velocity_ned, eom.quat_out, eom.omega_body_out]
        )
    )
    fr.effect(
        "propulsion_force", propulsion.force_body, unit="N", description="FRD 推进力"
    )
    fr.effect("gravity_force", gravity_body, unit="N", description="FRD 重力")
