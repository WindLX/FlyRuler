"""NED 导航、FRD 机体系下的顶层 SI F-16 植物装配。

标量在前的四元数表示机体相对 NED 的姿态。HIFI 气动消耗空气相对速度与角速度；
风成形和刚体方程由 std 负责，而 F-16 专有表、执行机构、质量不确定度、推力和
文档化的传感器向量由本包各块负责。
"""

from __future__ import annotations

from typing import cast

import fly_ruler_core as fr
from fly_ruler_core.api.types import SubsystemHandle
from fly_ruler_std.blocks.physics import (
    GroundContact,
    RigidBody6DOFConfig,
    RigidBody6DOFQuaternion,
)

from .components.actuator import F16Actuator
from .components.aero import F16Aero
from .components.lef import LeadingEdgeFlap
from .components.mass import F16Mass
from .components.propulsion import F16Propulsion
from .components.sensor import F16Sensor
from .components.wind import F16Wind
from .config import F16Config

__all__ = ["F16System"]

_DEFAULT_CONFIG = F16Config.default()


@fr.system(config=F16Config)
def F16System(cfg: F16Config = _DEFAULT_CONFIG) -> None:
    """组装完整的 F-16 植物、扰动与观测。

    ``u`` 为 ``[thrust_N, elevator_rad, aileron_rad, rudder_rad]``，``d`` 为
    四通道 Dryden 白噪声激励，``n`` 为固定 23 通道 ``clean_y/y`` 传感器布局的
    标准化噪声。地面接触只在 ``cfg.ground.enabled`` 为真时接入。

    Args:
        cfg: 完整 F-16 配置，默认使用模块级 ``_DEFAULT_CONFIG``。

    Examples:
        ```python
        import fly_ruler_core as fr
        from fr_f16 import F16Config, F16System

        cfg = F16Config.default()
        builder = F16System.build("Root", cfg)
        settings = fr.ModelSettings(integrator="rk4", dt=0.01)
        program = fr.compiler.prepare(builder, settings=settings)
        model = fr.runtime.bind(fr.compiler.compile(program, target=fr.targets.casadi))
        ```
    """

    u = fr.input(
        "u",
        (4,),
        description="Command [thrust_N, elevator_rad, aileron_rad, rudder_rad]",
    )
    d = fr.input("d", (4,), description="Dryden white-noise inputs [nu, nv, nw, np]")
    n = fr.input(
        "n", (23,), description="Standardized noise for the 23-channel sensor layout"
    )

    actuator = F16Actuator(cfg.actuator, name="actuator")
    wind = cast(SubsystemHandle, F16Wind("wind", cfg.wind))
    mass = F16Mass("mass", cfg.mass)
    aero = F16Aero("aero", cfg.aero)
    propulsion = F16Propulsion("propulsion", cfg.propulsion)
    lef = LeadingEdgeFlap("lef", cfg.lef)
    eom = RigidBody6DOFQuaternion(
        "eom",
        RigidBody6DOFConfig(
            enable_geodetic_output=False,
            enable_external_mass=True,
        ),
    )
    sensor = F16Sensor("sensor", cfg.sensor_noise)

    u >> actuator.command
    d >> wind.noise

    altitude = fr.math.vector([-eom.pos_ned_out[2]])
    altitude >> wind.altitude
    eom.vel_body_out >> wind.velocity
    eom.DCM >> wind.dcm

    # Aero forms air-relative velocity and rates inside one semantic block. This
    # also keeps subsystem output dimensions explicit at the connection boundary.
    eom.vel_body_out >> aero.vel_body
    eom.omega_body_out >> aero.omega_body
    wind.uvw >> aero.wind_uvw
    wind.omega >> aero.wind_omega
    altitude >> aero.altitude
    actuator.position_out >> aero.control
    lef.lef_out >> aero.d_lef

    altitude >> lef.altitude
    aero.tas >> lef.velocity
    aero.alpha >> lef.alpha

    actuator.position_out[0:1] >> propulsion.thrust
    mass.mass >> eom.mass
    mass.inertia >> eom.inertia
    mass.inertia_inv >> eom.inertia_inv

    # Gravity is positive Down in NED and must be rotated into FRD before it is
    # combined with aero and propulsion loads accepted by the rigid body.
    gravity_ned = fr.math.vector([0.0, 0.0, mass.mass[0] * 9.80665])
    gravity_body = eom.DCM.T @ gravity_ned
    if cfg.ground.enabled:
        ground = cast(SubsystemHandle, GroundContact("ground", cfg.ground))
        eom.pos_ned_out >> ground.position
        eom.vel_body_out >> ground.velocity_body
        eom.DCM >> ground.dcm
        eom.omega_body_out >> ground.omega_body
        ground_force_body = ground.force_body
        ground_moment_body = ground.moment_body
        total_force = (
            aero.force_body + propulsion.force_body + ground_force_body + gravity_body
        )
        total_moment = aero.moment_body + ground_moment_body
        non_gravitational_force = (
            aero.force_body + propulsion.force_body + ground_force_body
        )
    else:
        total_force = aero.force_body + propulsion.force_body + gravity_body
        total_moment = aero.moment_body
        non_gravitational_force = aero.force_body + propulsion.force_body
    total_force >> eom.force_body
    total_moment >> eom.moment_body

    # Accelerometers measure non-gravitational specific force. Wind affects it
    # through aerodynamic load but gravity itself is intentionally excluded.
    specific_force_body = non_gravitational_force / mass.mass
    eom.pos_ned_out >> sensor.position
    eom.velocity_ned >> sensor.velocity
    eom.euler_angles >> sensor.euler
    eom.omega_body_out >> sensor.gyro
    specific_force_body >> sensor.specific_force
    aero.alpha >> sensor.alpha
    aero.beta >> sensor.beta
    aero.tas >> sensor.tas
    aero.qbar_pa >> sensor.qbar
    actuator.position_out >> sensor.control
    n >> sensor.noise

    # moment/control 是控制效能 Jacobian 的真实查询入口，不是通用遥测别名。
    fr.export(
        clean_y=sensor.clean_y,
        y=sensor.measurement,
        moment_aero=aero.moment_body,
        control_actual=actuator.position_out,
    )
    fr.effect("force_gravity", gravity_body, unit="N", description="FRD 重力")
    fr.effect("force_total", total_force, unit="N", description="刚体合力")
    fr.effect("moment_total", total_moment, unit="N*m", description="刚体合力矩")
    if cfg.ground.enabled:
        fr.effect(
            "ground_force_body", ground_force_body, unit="N", description="FRD 接触合力"
        )
        fr.effect(
            "ground_moment_body",
            ground_moment_body,
            unit="N*m",
            description="FRD 接触合力矩",
        )
        fr.effect(
            "ground_penetrations",
            ground.penetrations,
            unit="m",
            description="三轮穿透量",
        )
        fr.effect(
            "ground_normal_forces",
            ground.normal_forces,
            unit="N",
            description="三轮法向力",
        )
        fr.effect(
            "ground_longitudinal_forces",
            ground.longitudinal_forces,
            unit="N",
            description="三轮纵向力",
        )
        fr.effect(
            "ground_lateral_forces",
            ground.lateral_forces,
            unit="N",
            description="三轮横向力",
        )
        fr.effect("ground_contact_count", ground.contact_count, description="接触轮数")
