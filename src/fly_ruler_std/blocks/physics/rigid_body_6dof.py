"""
六自由度刚体动力学 Component。

模拟飞行器在三维空间中的位置和姿态变化。

状态变量:
    pos_ned:     位置 [x, y, z] (NED 系)
    vel_body:    速度 [u, v, w] (机体系)
    quat:        SO3 四元数 (机体系相对 NED 系)
    omega_body:  角速度 [p, q, r] (机体系)

输入:
    force_body:  力 [Fx, Fy, Fz] (机体系)
    moment_body: 力矩 [Mx, My, Mz] (机体系)
"""

import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel, Field

from fly_ruler_std.libs.coordinates import (
    body_vel_to_flight_path,
    ned_position_to_geodetic,
)
from fly_ruler_std.libs.rotation import Quaternion


class RigidBody6DOFConfig(BaseModel):
    enable_external_mass: bool = False
    ref_lla: list[float] = Field(
        default=[0.0, 0.0, 0.0], description="Reference LLA [lat, lon, alt]"
    )
    mass: list[float] = Field(default=[1.0], description="Mass of the vehicle (kg)")
    inertia: list[list[float]] = Field(
        default=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        description="Inertia matrix (kg*m^2)",
    )
    inertia_inv: list[list[float]] = Field(
        default=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        description="Inverse of inertia matrix",
    )


_DEFAULT_CONFIG = RigidBody6DOFConfig()


@fr.block
def RigidBody6DOF(cfg: RigidBody6DOFConfig = _DEFAULT_CONFIG):
    """
    六自由度刚体动力学 Component。

    状态:
        pos_ned (3,), vel_body (3,), quat (4, SO3), omega_body (3,)

    输入:
        force_body (3,), moment_body (3,)
        [mass, inertia, inertia_inv] — 仅在 enable_external_mass=True 时
    """
    # 输入
    f_body = fr.input("force_body", (3,), unit="N", description="Force in body frame")
    m_body = fr.input(
        "moment_body", (3,), unit="N*m", description="Moment in body frame"
    )

    # 状态
    pos_ned = fr.state("pos_ned", (3,), unit="m", description="Position in NED frame")
    vel_body = fr.state(
        "vel_body", (3,), unit="m/s", description="Velocity in body frame"
    )
    quat = fr.state(
        "quat",
        (4,),
        unit="dimensionless",
        manifold="SO3",
        description="SO3 attitude (body relative to NED)",
    )
    omega_body = fr.state(
        "omega_body", (3,), unit="rad/s", description="Angular velocity in body frame"
    )

    # 参数/输入（质量属性）
    if cfg.enable_external_mass:
        mass = fr.input("mass", (1,), unit="kg", description="Mass of the vehicle")
        inertia = fr.input(
            "inertia", (3, 3), unit="kg*m^2", description="Inertia matrix"
        )
        inertia_inv = fr.input(
            "inertia_inv",
            (3, 3),
            unit="1/(kg*m^2)",
            description="Inverse of inertia matrix",
        )
    else:
        mass = fr.param(
            "mass", (1,), unit="kg", default=np.array(cfg.mass), description="Mass"
        )
        inertia = fr.param(
            "inertia",
            (3, 3),
            unit="kg*m^2",
            default=np.array(cfg.inertia),
            description="Inertia matrix",
        )
        inertia_inv = fr.param(
            "inertia_inv",
            (3, 3),
            unit="1/(kg*m^2)",
            default=np.array(cfg.inertia_inv),
            description="Inverse of inertia matrix",
        )

    ref_lla = fr.param(
        "ref_lla",
        (3,),
        unit="deg,m",
        default=np.array(cfg.ref_lla),
        description="Reference LLA",
    )

    # ---- 导数计算 ----
    # 需要 MathBackend，但这些 fr.math 表达式在 eval 时 dispatch
    # 由于 libs 中函数需要 backend 作为第一个参数，这里作为 param 传入
    # 实际运行时 eval_expr 会调用 backend 方法

    # 速度 → NED 系（需要 Quaternion rotate，简化处理：在 eval 时通过 backend dispatch）
    # 直接用 bodied velocity + quaternion 的状态方程

    # dpos_ned = DCM @ vel_body (DCM from quat)
    # dvel_body = force_body / mass - omega_body × vel_body
    # dquat ∈ so3 tangent: omega_body
    # domega_body = I^{-1} @ (moment_body - omega_body × I @ omega_body)

    acc = f_body / mass - fr.math.cross(omega_body, vel_body)
    domega = inertia_inv @ (m_body - fr.math.cross(omega_body, inertia @ omega_body))

    # State-dependent outputs (can be computed from states alone)
    pos_lla = ned_position_to_geodetic(pos_ned, ref_lla)
    euler_angles = Quaternion.to_euler(quat)
    DCM = Quaternion.to_dcm(quat)

    # Flight path angles
    gamma_rad, chi_rad = body_vel_to_flight_path(vel_body)

    # Velocity in NED frame
    vel_ned = DCM @ vel_body  # approximation: pos_ned dot

    return fr.io(
        # State-pass-through outputs
        pos_ned_out=fr.output(
            pos_ned, dim=(3,), unit="m", description="Position in NED frame"
        ),
        vel_body_out=fr.output(
            vel_body, dim=(3,), unit="m/s", description="Velocity in body frame"
        ),
        quat_out=fr.output(
            quat, dim=(4,), unit="dimensionless", description="Quaternion"
        ),
        omega_body_out=fr.output(
            omega_body, dim=(3,), unit="rad/s", description="Angular velocity"
        ),
        # Derived outputs
        pos_lla=fr.output(
            pos_lla, dim=(3,), unit="deg,m", description="Position in LLA"
        ),
        velocity_ned=fr.output(
            vel_ned, dim=(3,), unit="m/s", description="Velocity in NED frame"
        ),
        euler_angles=fr.output(
            euler_angles, dim=(3,), unit="rad", description="Euler angles"
        ),
        DCM=fr.output(
            DCM, dim=(3, 3), unit="dimensionless", description="Direction Cosine Matrix"
        ),
        gamma=fr.output(
            gamma_rad, dim=(1,), unit="rad", description="Flight path angle"
        ),
        chi=fr.output(chi_rad, dim=(1,), unit="rad", description="Course angle"),
        # Input-dependent outputs
        acceleration_body=fr.output(
            acc, dim=(3,), unit="m/s^2", description="Acceleration in body frame"
        ),
        angular_acceleration_body=fr.output(
            domega,
            dim=(3,),
            unit="rad/s^2",
            description="Angular acceleration in body frame",
        ),
        # Dynamics
        dynamics=fr.dynamics(
            {
                pos_ned: vel_ned,
                vel_body: acc,
                quat: omega_body,  # SO3 tangent: omega is the Lie algebra element
                omega_body: domega,
            }
        ),
    )
