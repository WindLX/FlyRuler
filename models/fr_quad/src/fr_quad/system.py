"""FlyRuler 六自由度四旋翼的顶层接线。

世界量使用 NED 轴，机体系量使用 FRD 轴；四元数状态为 scalar-first
`[w, x, y, z]`，表示 body 相对 NED 的姿态。刚体方程与 SO(3) 积分委托给标准
`RigidBody6DOFQuaternion` 块，本模块只负责装配各物理子系统。
"""

from __future__ import annotations

import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_std.blocks.physics import (
    ConstantGravity,
    ConstantGravityConfig,
    GroundContact,
    RigidBody6DOFConfig,
    RigidBody6DOFQuaternion,
    solve_static_ground_pose,
)

from fr_quad.blocks import (
    ExternalWind,
    MassProperties,
    QuadRotorAerodynamics,
    QuadRotorMotor,
    QuadSensor,
)
from fr_quad.config import QuadRotorConfig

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
        (19,),
        description="Standardized noise for the fixed 19-channel sensor layout",
    )

    # Instantiate each physical subsystem once.  Runtime uncertainty lives in
    # block parameters; nominal configuration remains compile-time data.
    mass = MassProperties("mass", cfg)
    rb = RigidBody6DOFQuaternion(
        "rb",
        cfg=RigidBody6DOFConfig(
            enable_external_mass=True,
            enable_geodetic_output=False,
        ),
    )
    rotor = QuadRotorMotor("rotor", cfg)
    aero = QuadRotorAerodynamics("aero", cfg)
    gravity = ConstantGravity(
        "gravity",
        ConstantGravityConfig(
            g0=9.80665,
            enable_external_mass=True,
            mass=[cfg.mass],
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

    fr.export(
        pos_ned=rb.pos_ned_out,
        vel_body=rb.vel_body_out,
        vel_ned=rb.velocity_ned,
        quat=rb.quat_out,
        omega_body=rb.omega_body_out,
        euler=rb.euler_angles,
        rpm=rotor.motor_rpms_out,
        specific_force_body=specific_force_body,
        mass=mass.mass,
        inertia=mass.inertia,
        wind_body=wind.wind_body,
        air_velocity_body=air_velocity_body,
        ground_force_body=ground.force_body,
        ground_moment_body=ground.moment_body,
        ground_penetrations=ground.penetrations,
        ground_normal_forces=ground.normal_forces,
        ground_longitudinal_forces=ground.longitudinal_forces,
        ground_lateral_forces=ground.lateral_forces,
        ground_contact_count=ground.contact_count,
        clean_y=sensor.clean_y,
        y=sensor.measurement,
    )


def build_initial_state(
    model: RuntimeInstance,
    cfg: QuadRotorConfig = _DEFAULT_CONFIG,
    *,
    altitude_agl_m: float = 0.0,
    motor_rpm: float | None = None,
) -> np.ndarray:
    """在指定离地高度构造水平静止的初始状态。

    Args:
        model: 编译后的 `QuadSystem`，其完整变量路径用于组装状态。
        cfg: 编译 `model` 时使用的配置。
        altitude_agl_m: 最低配置接触点到地面的间隙，m，必须非负；取 0 时接触点
            位于静态弹簧预压位置，而不是重心高度为零。
        motor_rpm: 可选的四旋翼统一初始转速，rpm；`None` 使用配置的标称近似
            悬停转速，取 0 适合落震试验。

    Returns:
        `np.ndarray` 初始状态向量，四元数为 scalar-first 单位四元数。

    Raises:
        ValueError: `altitude_agl_m` 为负时抛出。

    Note:
        在启用接触且间隙为零时，重心会因静态弹簧压缩 `mg/(N*k)` 下移，使四个
        接触点只在 `motor_rpm=0` 时平衡标称重力。非零初始转速会额外产生升力，
        因此不是地面平衡态。

    Examples:
        ```python
        from fly_ruler_core import ModelSettings, artifacts, compiler, targets

        from fr_quad import QuadSystem, build_initial_state, load_config

        cfg = load_config("models/fr_quad/config.toml")
        ir = QuadSystem.build("Root", cfg)
        settings = ModelSettings(integrator="rk4", dt=0.01)
        program = compiler.prepare(ir, settings=settings)
        model = runtime.bind(compiler.compile(program, target=targets.casadi))
        x0 = build_initial_state(model, cfg, altitude_agl_m=1.0)
        ```
    """

    if altitude_agl_m < 0.0:
        raise ValueError("altitude_agl_m must be nonnegative")
    if cfg.ground.enabled:
        position_down, roll, pitch = solve_static_ground_pose(
            cfg.ground, cfg.mass * 9.80665
        )
        position_down -= altitude_agl_m
    else:
        position_down = -altitude_agl_m
        roll = 0.0
        pitch = 0.0
    roll_half = 0.5 * roll
    pitch_half = 0.5 * pitch
    quat = np.array(
        [
            np.cos(roll_half) * np.cos(pitch_half),
            np.sin(roll_half) * np.cos(pitch_half),
            np.cos(roll_half) * np.sin(pitch_half),
            -np.sin(roll_half) * np.sin(pitch_half),
        ]
    )
    initial_rpm = cfg.initial_rpm if motor_rpm is None else motor_rpm
    return model.to_numpy(
        model.x.build(
            {
                "Root.rb::pos_ned": np.array([0.0, 0.0, position_down]),
                "Root.rb::vel_body": np.zeros(3),
                "Root.rb::quat": quat,
                "Root.rb::omega_body": np.zeros(3),
                "Root.rotor::motor_rpms": np.full(4, initial_rpm, dtype=np.float64),
            }
        )
    ).reshape(-1)
