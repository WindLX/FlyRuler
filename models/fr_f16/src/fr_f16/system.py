"""NED 导航、FRD 机体系下的顶层 SI F-16 植物装配。

标量在前的四元数表示机体相对 NED 的姿态。HIFI 气动消耗空气相对速度与角速度；
风成形和刚体方程由 std 负责，而 F-16 专有表、执行机构、质量不确定度、推力和
文档化的传感器向量由本包各块负责。
"""

from __future__ import annotations

from typing import cast

import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core.api.types import SubsystemHandle
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_std.blocks.physics import (
    GroundContact,
    RigidBody6DOFConfig,
    RigidBody6DOFQuaternion,
    solve_static_ground_pose,
)

from .blocks import (
    F16Actuator,
    F16Aero,
    F16Mass,
    F16Propulsion,
    F16Sensor,
    F16Wind,
    LeadingEdgeFlap,
)
from .config import F16Config
from .model import initial_lef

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
        from fly_ruler_core import api as fr
        from fr_f16 import F16Config, F16System

        cfg = F16Config.default()
        builder = F16System.build("Root", cfg)
        from fly_ruler_core import ModelSettings, artifacts, compiler, targets
        settings = ModelSettings(integrator="rk4", dt=0.01)
        program = compiler.prepare(builder, settings=settings)
        model = runtime.bind(compiler.compile(program, target=targets.casadi))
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

    actuator = F16Actuator(cfg.limits, name="actuator")
    wind = cast(SubsystemHandle, F16Wind("wind", cfg))
    mass = F16Mass("mass", cfg)
    aero = F16Aero("aero", cfg)
    propulsion = F16Propulsion("propulsion", cfg.uncertainty)
    lef = LeadingEdgeFlap("lef", cfg)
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
        d_lef=lef.lef_out,
        d_lef_deg=lef.lef_deg,
        mass=mass.mass,
        inertia=mass.inertia,
        wind_uvw=wind.uvw,
        wind_omega=wind.omega,
        wind_steady=wind.steady,
        wind_gust=wind.gust,
        specific_force_body=specific_force_body,
        clean_y=sensor.clean_y,
        y=sensor.measurement,
        force_aero=aero.force_body,
        moment_aero=aero.moment_body,
        thrust_force=propulsion.force_body,
        force_gravity=gravity_body,
        force_total=total_force,
        moment_total=total_moment,
        coefficients=aero.coefficients,
        mach=aero.mach,
        qbar_pa=aero.qbar_pa,
        ps_pa=aero.ps_pa,
        tas=aero.tas,
        alpha=aero.alpha,
        beta=aero.beta,
        alpha_deg=aero.alpha_deg,
        beta_deg=aero.beta_deg,
        altitude=altitude,
    )
    if cfg.ground.enabled:
        fr.export(
            ground_force_body=ground_force_body,
            ground_moment_body=ground_moment_body,
            ground_penetrations=ground.penetrations,
            ground_normal_forces=ground.normal_forces,
            ground_longitudinal_forces=ground.longitudinal_forces,
            ground_lateral_forces=ground.lateral_forces,
            ground_contact_count=ground.contact_count,
        )


def build_initial_state[ArrayT](
    model: RuntimeInstance[ArrayT],
    cfg: F16Config = _DEFAULT_CONFIG,
) -> np.ndarray:
    """用完整变量路径构建 27 元标称初始状态。

    Args:
        model: 已编译的 F-16 模型。
        cfg: 提供初始位置、速度、四元数、角速度和舵面的配置。

    Returns:
        27 元 ``float64`` 状态向量，含 ``Root.lef::lef``、
        ``Root.lef::feedback_state`` 和
        ``Root.wind.dryden::u_gw/v_gw/w_gw/p_gw/q_gw/r_gw`` 六个 Dryden 内部状态。

    Examples:
        ```python
        from fly_ruler_core import api as fr
        from fr_f16 import F16Config, F16System, build_initial_state

        cfg = F16Config.default()
        from fly_ruler_core import ModelSettings, artifacts, compiler, targets
        settings = ModelSettings(integrator="rk4", dt=0.01)
        program = compiler.prepare(F16System.build("Root", cfg), settings=settings)
        model = runtime.bind(compiler.compile(program, target=targets.casadi))
        x0 = build_initial_state(model, cfg)
        ```
    """

    pos = np.asarray(cfg.initial.pos_ned, dtype=np.float64)
    vel = np.asarray(cfg.initial.vel_body, dtype=np.float64)
    quat = np.asarray(cfg.initial.quat, dtype=np.float64)
    omega = np.asarray(cfg.initial.omega_body, dtype=np.float64)
    control = np.asarray(cfg.initial.control, dtype=np.float64)
    tas = float(np.linalg.norm(vel))
    alpha = float(np.arctan2(vel[2], vel[0]))
    lef = initial_lef(float(-pos[2]), tas, alpha, cfg.atmosphere)
    return np.asarray(
        model.to_numpy(
            model.x.build(
                {
                    "Root.eom::pos_ned": pos,
                    "Root.eom::vel_body": vel,
                    "Root.eom::quat": quat,
                    "Root.eom::omega_body": omega,
                    "Root.actuator::position": control,
                    "Root.lef::lef": np.array([lef]),
                    "Root.lef::feedback_state": np.array([-np.degrees(alpha)]),
                    "Root.wind.dryden::u_gw": np.zeros(1),
                    "Root.wind.dryden::v_gw": np.zeros(2),
                    "Root.wind.dryden::w_gw": np.zeros(2),
                    "Root.wind.dryden::p_gw": np.zeros(1),
                    "Root.wind.dryden::q_gw": np.zeros(1),
                    "Root.wind.dryden::r_gw": np.zeros(1),
                }
            )
        ),
        dtype=float,
    )


def build_input[ArrayT](
    model: RuntimeInstance[ArrayT],
    command: list[float] | np.ndarray | None = None,
    *,
    dryden_noise: list[float] | np.ndarray | None = None,
    sensor_noise: list[float] | np.ndarray | None = None,
) -> np.ndarray:
    """构建完整的 ``u/d/n`` 向量，缺省为确定性零值。

    Args:
        model: 已编译的 F-16 模型。
        command: 4 元控制 ``[thrust_N, elevator_rad, aileron_rad, rudder_rad]``；
            为 ``None`` 时使用默认初始舵面。
        dryden_noise: 4 元 Dryden 白噪声输入；为 ``None`` 时取零。
        sensor_noise: 23 元标准化传感器噪声；为 ``None`` 时取零。

    Returns:
        按 ``model.u`` 布局拼接的 ``u/d/n`` 向量。

    Examples:
        ```python
        from fly_ruler_core import api as fr
        from fr_f16 import F16Config, F16System, build_input

        cfg = F16Config.default()
        from fly_ruler_core import ModelSettings, artifacts, compiler, targets
        settings = ModelSettings(integrator="rk4", dt=0.01)
        program = compiler.prepare(F16System.build("Root", cfg), settings=settings)
        model = runtime.bind(compiler.compile(program, target=targets.casadi))
        u0 = build_input(model, cfg.initial.control)
        ```
    """

    if command is None:
        command = _DEFAULT_CONFIG.initial.control
    return np.asarray(
        model.to_numpy(
            model.u.build(
                {
                    "Root::u": np.asarray(command, dtype=float),
                    "Root::d": np.zeros(4)
                    if dryden_noise is None
                    else np.asarray(dryden_noise, dtype=float),
                    "Root::n": np.zeros(23)
                    if sensor_noise is None
                    else np.asarray(sensor_noise, dtype=float),
                }
            )
        ),
        dtype=float,
    )


def build_ground_initial_state[ArrayT](
    model: RuntimeInstance[ArrayT],
    cfg: F16Config,
    *,
    forward_speed_mps: float = 0.0,
    altitude_agl_m: float = 0.0,
    sink_rate_mps: float = 0.0,
) -> np.ndarray:
    """构建用于地面滑跑或接地的跑道相对状态。

    ``forward_speed_mps`` 是沿 NED 正北的水平速度，``sink_rate_mps`` 是正的
    NED 下降速度。两者在写入刚体状态前旋转到 FRD，因此带俯仰的接地姿态不会
    产生非预期的爬升或下沉。

    Args:
        model: 已编译的 F-16 模型。
        cfg: F-16 配置，提供植物常数与地面接触几何。
        forward_speed_mps: 沿 NED 正北的水平速度 ``[m/s]``，须有限且非负。
        altitude_agl_m: 离地高度 ``[m]``，须有限且非负。
        sink_rate_mps: NED 下降速度 ``[m/s]``，须有限且非负。

    Returns:
        27 元 ``float64`` 状态向量。

    Raises:
        ValueError: 任一标量输入非有限或为负。

    Examples:
        ```python
        from fly_ruler_core import api as fr
        from fr_f16 import F16Config, F16System, build_ground_initial_state

        cfg = F16Config.default(enable_ground=True)
        from fly_ruler_core import ModelSettings, artifacts, compiler, targets
        settings = ModelSettings(integrator="rk4", dt=0.01)
        program = compiler.prepare(F16System.build("Root", cfg), settings=settings)
        model = runtime.bind(compiler.compile(program, target=targets.casadi))
        x0 = build_ground_initial_state(model, cfg, forward_speed_mps=50.0)
        ```
    """

    if not np.isfinite(forward_speed_mps) or forward_speed_mps < 0.0:
        raise ValueError("forward_speed_mps must be finite and nonnegative")
    if not np.isfinite(altitude_agl_m) or altitude_agl_m < 0.0:
        raise ValueError("altitude_agl_m must be finite and nonnegative")
    if not np.isfinite(sink_rate_mps) or sink_rate_mps < 0.0:
        raise ValueError("sink_rate_mps must be finite and nonnegative")
    weight = cfg.constants.mass * 9.80665
    down, roll, pitch = solve_static_ground_pose(cfg.ground, weight)
    down -= altitude_agl_m
    roll_half = roll * 0.5
    pitch_half = pitch * 0.5
    quat = np.array(
        [
            np.cos(roll_half) * np.cos(pitch_half),
            np.sin(roll_half) * np.cos(pitch_half),
            np.cos(roll_half) * np.sin(pitch_half),
            -np.sin(roll_half) * np.sin(pitch_half),
        ]
    )
    cr, sr = np.cos(roll), np.sin(roll)
    cp, sp = np.cos(pitch), np.sin(pitch)
    dcm = np.array(
        [
            [cp, sr * sp, cr * sp],
            [0.0, cr, -sr],
            [-sp, sr * cp, cr * cp],
        ]
    )
    velocity_body = dcm.T @ np.array([forward_speed_mps, 0.0, sink_rate_mps])
    lef = initial_lef(-down, forward_speed_mps, 0.0, cfg.atmosphere)
    return np.asarray(
        model.to_numpy(
            model.x.build(
                {
                    "Root.eom::pos_ned": np.array([0.0, 0.0, down]),
                    "Root.eom::vel_body": velocity_body,
                    "Root.eom::quat": quat,
                    "Root.eom::omega_body": np.zeros(3),
                    "Root.actuator::position": np.asarray(
                        cfg.initial.control, dtype=float
                    ),
                    "Root.lef::lef": np.array([lef]),
                    "Root.lef::feedback_state": np.zeros(1),
                    "Root.wind.dryden::u_gw": np.zeros(1),
                    "Root.wind.dryden::v_gw": np.zeros(2),
                    "Root.wind.dryden::w_gw": np.zeros(2),
                    "Root.wind.dryden::p_gw": np.zeros(1),
                    "Root.wind.dryden::q_gw": np.zeros(1),
                    "Root.wind.dryden::r_gw": np.zeros(1),
                }
            )
        ),
        dtype=float,
    )
