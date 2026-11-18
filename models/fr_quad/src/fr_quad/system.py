"""FlyRuler 六自由度四旋翼的顶层接线。

世界量使用 NED 轴，机体系量使用 FRD 轴；四元数状态为 scalar-first
`[w, x, y, z]`，表示 body 相对 NED 的姿态。刚体方程与 SO(3) 积分委托给标准
`RigidBody6DOFQuaternion` 块，本模块只负责装配各物理子系统。
"""

from __future__ import annotations

import fly_ruler_core as fr
from fly_ruler_std.blocks.physics import (
    ConstantGravity,
    ConstantGravityConfig,
    GroundContact,
    RigidBody6DOFConfig,
    RigidBody6DOFQuaternion,
)

from .components.mass import MassProperties
from .components.rotor import QuadRotorAerodynamics, QuadRotorMotor
from .components.sensor import QuadSensor
from .components.wind import ExternalWind
from .config import QuadRotorConfig
from .layout import Y_DIM

__all__ = ["QuadSystem"]

_DEFAULT_CONFIG = QuadRotorConfig()


@fr.system(config=QuadRotorConfig)
def QuadSystem(cfg: QuadRotorConfig = _DEFAULT_CONFIG) -> None:
    """装配完整被控对象并导出真值与测量信号。

    Args:
        cfg: 四旋翼配置，提供质量、惯量、动力标定、地面接触与传感器噪声参数。

    Note:
        信号流为：电机指令 -> 电机滞后 -> RPM -> 螺旋桨力与力矩；NED 风 -> FRD
        相对气流速度 -> 机体阻力；重力与四点地面接触载荷；以上汇总后进入刚体，
        刚体真值、比力与 RPM 再组成传感器向量。

        根输入端口：
        - `motor_cmds`：`(4,)` 归一化电机指令，固定旋翼顺序 `FR, RL, FL, RR`。
        - `wind_ned`：`(3,)` 外部给定 NED 风速，m/s。
        - `sensor_noise`：`(19,)` 固定 19 通道布局的标准化噪声。

        传感器噪声是显式输入，因此确定性、随机与 HITL 调用方共享同一个被控对象。
    """

    motor_cmds = fr.input(
        "motor_cmds", (4,), description="Normalized motor commands [-1, 1]"
    )
    wind_ned = fr.input(
        "wind_ned", (3,), unit="m/s", description="Externally supplied NED wind"
    )
    sensor_noise = fr.input(
        "sensor_noise",
        (Y_DIM,),
        description="Standardized noise for the fixed 19-channel sensor layout",
    )

    # Instantiate each physical subsystem once.  Runtime uncertainty lives in
    # block parameters; nominal configuration remains compile-time data.
    mass = MassProperties("mass", cfg.mass)
    rb = RigidBody6DOFQuaternion(
        "rb",
        cfg=RigidBody6DOFConfig(
            enable_external_mass=True,
            enable_geodetic_output=False,
        ),
    )
    rotor = QuadRotorMotor("rotor", cfg.motor)
    aero = QuadRotorAerodynamics("aero", cfg.aero)
    gravity = ConstantGravity(
        "gravity",
        ConstantGravityConfig(
            g0=9.80665,
            enable_external_mass=True,
            mass=[cfg.mass.mass],
        ),
    )
    wind = ExternalWind("wind")
    ground = GroundContact("ground", cfg.ground)
    sensor = QuadSensor("sensor", cfg.sensor_noise)

    # Propulsion chain: normalized command -> dynamic RPM -> static aero loads.
    motor_cmds >> rotor.motor_cmds
    rotor.motor_rpms_out >> aero.motor_rpms

    # ``DCM`` maps FRD vectors to NED.  Its transpose maps NED wind into FRD,
    # where subtracting it from vehicle velocity produces air-relative speed.
    wind_ned >> wind.wind_ned
    rb.DCM >> wind.dcm
    air_velocity_body = rb.vel_body_out - wind.wind_body
    air_velocity_body >> aero.vel_air_body

    # Mass properties feed every consumer from one runtime-adjustable source.
    mass.mass >> rb.mass
    mass.inertia >> rb.inertia
    mass.inertia_inv >> rb.inertia_inv
    mass.mass >> gravity.mass

    # Contact-point kinematics require pose, translational velocity and angular
    # velocity.  The ground block returns loads already expressed in FRD.
    rb.pos_ned_out >> ground.position
    rb.vel_body_out >> ground.velocity_body
    rb.DCM >> ground.dcm
    rb.omega_body_out >> ground.omega_body

    # The rigid body accepts all loads in FRD.  ConstantGravity outputs a NED
    # gravitational force, so rotate it before summing with aero/contact loads.
    gravity_body = rb.DCM.T @ gravity.g_ned
    total_force_body = aero.force_body + ground.force_body + gravity_body
    total_moment_body = aero.moment_body + ground.moment_body
    total_force_body >> rb.force_body
    total_moment_body >> rb.moment_body

    # Accelerometers measure proper/specific force and therefore exclude the
    # gravitational term.  Contact force is included because it is a real
    # support force sensed by an IMU resting on the ground.
    specific_force_body = (aero.force_body + ground.force_body) / mass.mass
    rb.pos_ned_out >> sensor.position
    rb.velocity_ned >> sensor.velocity
    rb.euler_angles >> sensor.euler
    rb.omega_body_out >> sensor.gyro
    specific_force_body >> sensor.specific_force
    rotor.motor_rpms_out >> sensor.rpm
    sensor_noise >> sensor.noise

    # 反馈保留物理测量；状态从 x 读取，独立诊断按其所有者进入 effects。
    fr.export(clean_y=sensor.clean_y, y=sensor.measurement)
    fr.effect("mass", mass.mass, unit="kg", description="运行时质量")
    fr.effect("inertia", mass.inertia, unit="kg*m^2", description="运行时 FRD 惯量")
    fr.effect("wind_body", wind.wind_body, unit="m/s", description="FRD 风速")
    fr.effect(
        "air_velocity_body",
        air_velocity_body,
        unit="m/s",
        description="FRD 空气相对速度",
    )
    fr.effect(
        "ground_force_body", ground.force_body, unit="N", description="FRD 地面合力"
    )
    fr.effect(
        "ground_moment_body",
        ground.moment_body,
        unit="N*m",
        description="FRD 地面合力矩",
    )
    fr.effect(
        "ground_penetrations",
        ground.penetrations,
        unit="m",
        description="四接触点穿透量",
    )
    fr.effect(
        "ground_normal_forces",
        ground.normal_forces,
        unit="N",
        description="四接触点法向力",
    )
    fr.effect(
        "ground_longitudinal_forces",
        ground.longitudinal_forces,
        unit="N",
        description="四接触点纵向摩擦力",
    )
    fr.effect(
        "ground_lateral_forces",
        ground.lateral_forces,
        unit="N",
        description="四接触点横向摩擦力",
    )
    fr.effect("ground_contact_count", ground.contact_count, description="接触点数")
