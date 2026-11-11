"""支持四元数或旋转矩阵姿态存储的六自由度刚体。"""

import numpy as np
from fly_ruler_core import api as fr
from pydantic import BaseModel, Field

from fly_ruler_std.libs.coordinates import (
    ned_position_to_geodetic,
    ned_vel_to_flight_path,
)
from fly_ruler_std.libs.rotation import Quaternion, RotationMatrix


class RigidBody6DOFConfig(BaseModel):
    """六自由度刚体的编译期配置。"""

    enable_external_mass: bool = False
    """质量、惯量与惯量逆是否由外部输入提供。"""
    enable_geodetic_output: bool = Field(
        default=True,
        description="Declare ref_lla parameter and pos_lla output",
    )
    """是否声明 `ref_lla` 参数与 `pos_lla` 输出。"""
    ref_lla: list[float] = Field(
        default=[0.0, 0.0, 0.0], description="Reference LLA [lat, lon, alt]"
    )
    """参考大地坐标 `[纬度, 经度, 高度]`，单位 deg,deg,m。"""
    mass: float = Field(default=1.0, description="Mass of the vehicle (kg)")
    """飞行器质量，单位 kg，默认 1.0。"""
    inertia: list[list[float]] = Field(
        default=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        description="Inertia matrix (kg*m^2)",
    )
    """惯量矩阵，单位 kg*m^2，默认 3x3 单位阵。"""
    inertia_inv: list[list[float]] = Field(
        default=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]],
        description="Inverse of inertia matrix",
    )
    """惯量矩阵的逆，默认 3x3 单位阵。"""


_DEFAULT_CONFIG = RigidBody6DOFConfig()


@fr.block(config=RigidBody6DOFConfig)
def RigidBody6DOFQuaternion(cfg: RigidBody6DOFConfig = _DEFAULT_CONFIG) -> None:
    """构造以四元数存储姿态的六自由度刚体 Block。

    Args:
        cfg: 刚体配置，给出质量、惯量来源、大地坐标输出与参考点。

    Note:
        输入为机体系力 `force_body` 与力矩 `moment_body`。状态为
        `pos_ned`、`vel_body`、SO(3) 四元数 `quat` 与 `omega_body`。
        输出含 `pos_ned_out`、`vel_body_out`、`quat_out` 与
        `omega_body_out`，以及 `velocity_ned`、`euler_angles`、`DCM`、
        `gamma`、`chi`、`acceleration_body` 与
        `angular_acceleration_body`；启用大地输出时另有 `pos_lla`。
        `cfg.enable_external_mass` 为 `True` 时质量与惯量来自输入，否则
        来自参数。

    Examples:
        ```python
        @fr.system
        def Sys():
            force = fr.input("force", (3,))
            moment = fr.input("moment", (3,))
            cfg = RigidBody6DOFConfig(enable_geodetic_output=False)
            body = RigidBody6DOFQuaternion("body", cfg)
            force >> body.force_body
            moment >> body.moment_body
            fr.export(dcm=body.DCM)
        ```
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
            "mass", (1,), unit="kg", default=np.array([cfg.mass]), description="Mass"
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

    # ---- 导数计算 ----
    acc = f_body / mass - fr.math.cross(omega_body, vel_body)
    domega = inertia_inv @ (m_body - fr.math.cross(omega_body, inertia @ omega_body))

    # State-dependent outputs (can be computed from states alone)
    euler_angles = Quaternion.to_euler(quat)
    DCM = Quaternion.to_matrix(quat)

    # 先从 FRD 速度旋到 NED，再计算相对地面的航迹角/航向角。
    vel_ned = DCM @ vel_body
    gamma_rad, chi_rad = ned_vel_to_flight_path(vel_ned)

    # 输出声明
    fr.output(
        "pos_ned_out", pos_ned, dim=(3,), unit="m", description="Position in NED frame"
    )
    fr.output(
        "vel_body_out",
        vel_body,
        dim=(3,),
        unit="m/s",
        description="Velocity in body frame",
    )
    fr.output(
        "quat_out", quat, dim=(4,), unit="dimensionless", description="Quaternion"
    )
    fr.output(
        "omega_body_out",
        omega_body,
        dim=(3,),
        unit="rad/s",
        description="Angular velocity",
    )
    if cfg.enable_geodetic_output:
        ref_lla = fr.param(
            "ref_lla",
            (3,),
            unit="deg,m",
            default=np.array(cfg.ref_lla),
            description="Reference LLA",
        )
        pos_lla = ned_position_to_geodetic(pos_ned, ref_lla)
        fr.output(
            "pos_lla", pos_lla, dim=(3,), unit="deg,m", description="Position in LLA"
        )
    fr.output(
        "velocity_ned",
        vel_ned,
        dim=(3,),
        unit="m/s",
        description="Velocity in NED frame",
    )
    fr.output(
        "euler_angles",
        euler_angles,
        dim=(3,),
        unit="rad",
        description="Euler angles",
    )
    fr.output(
        "DCM",
        DCM,
        dim=(3, 3),
        unit="dimensionless",
        description="Direction Cosine Matrix",
    )
    fr.output(
        "gamma",
        gamma_rad,
        dim=(1,),
        unit="rad",
        description="NED ground-velocity flight-path angle, positive climb",
    )
    fr.output(
        "chi",
        chi_rad,
        dim=(1,),
        unit="rad",
        description="NED ground-velocity course, north toward east",
    )
    fr.output(
        "acceleration_body",
        acc,
        dim=(3,),
        unit="m/s^2",
        description="Acceleration in body frame",
    )
    fr.output(
        "angular_acceleration_body",
        domega,
        dim=(3,),
        unit="rad/s^2",
        description="Angular acceleration in body frame",
    )

    # 动力学
    fr.dynamics(
        {
            pos_ned: vel_ned,
            vel_body: acc,
            quat: omega_body,  # SO3 tangent: omega is the Lie algebra element
            omega_body: domega,
        }
    )


@fr.block(config=RigidBody6DOFConfig)
def RigidBody6DOFMatrix(cfg: RigidBody6DOFConfig = _DEFAULT_CONFIG) -> None:
    """构造以旋转矩阵存储姿态的六自由度刚体 Block。

    Args:
        cfg: 刚体配置，给出质量、惯量来源、大地坐标输出与参考点。

    Note:
        动力学方程与 `RigidBody6DOFQuaternion` 相同，但姿态状态是 3x3
        的 SO(3) 旋转矩阵 `rotation_matrix`，对应输出
        `rotation_matrix_out`。输入、其余状态与输出端口一致。
    """
    f_body = fr.input("force_body", (3,), unit="N", description="Force in body frame")
    m_body = fr.input(
        "moment_body", (3,), unit="N*m", description="Moment in body frame"
    )

    pos_ned = fr.state("pos_ned", (3,), unit="m", description="Position in NED frame")
    vel_body = fr.state(
        "vel_body", (3,), unit="m/s", description="Velocity in body frame"
    )
    rotation_matrix = fr.state(
        "rotation_matrix",
        (3, 3),
        unit="dimensionless",
        manifold="SO3",
        description="SO3 body-to-NED rotation matrix",
    )
    omega_body = fr.state(
        "omega_body", (3,), unit="rad/s", description="Angular velocity in body frame"
    )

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
            "mass", (1,), unit="kg", default=np.array([cfg.mass]), description="Mass"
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

    acc = f_body / mass - fr.math.cross(omega_body, vel_body)
    domega = inertia_inv @ (m_body - fr.math.cross(omega_body, inertia @ omega_body))
    euler_angles = RotationMatrix.to_euler(rotation_matrix)
    vel_ned = RotationMatrix.rotate_vector(rotation_matrix, vel_body)
    gamma_rad, chi_rad = ned_vel_to_flight_path(vel_ned)

    fr.output(
        "pos_ned_out", pos_ned, dim=(3,), unit="m", description="Position in NED frame"
    )
    fr.output(
        "vel_body_out",
        vel_body,
        dim=(3,),
        unit="m/s",
        description="Velocity in body frame",
    )
    fr.output(
        "rotation_matrix_out",
        rotation_matrix,
        dim=(3, 3),
        unit="dimensionless",
        description="Body-to-NED rotation matrix",
    )
    fr.output(
        "omega_body_out",
        omega_body,
        dim=(3,),
        unit="rad/s",
        description="Angular velocity",
    )
    if cfg.enable_geodetic_output:
        ref_lla = fr.param(
            "ref_lla",
            (3,),
            unit="deg,m",
            default=np.array(cfg.ref_lla),
            description="Reference LLA",
        )
        pos_lla = ned_position_to_geodetic(pos_ned, ref_lla)
        fr.output(
            "pos_lla", pos_lla, dim=(3,), unit="deg,m", description="Position in LLA"
        )
    fr.output(
        "velocity_ned",
        vel_ned,
        dim=(3,),
        unit="m/s",
        description="Velocity in NED frame",
    )
    fr.output(
        "euler_angles",
        euler_angles,
        dim=(3,),
        unit="rad",
        description="Euler angles",
    )
    fr.output(
        "DCM",
        rotation_matrix,
        dim=(3, 3),
        unit="dimensionless",
        description="Direction Cosine Matrix",
    )
    fr.output(
        "gamma",
        gamma_rad,
        dim=(1,),
        unit="rad",
        description="NED ground-velocity flight-path angle, positive climb",
    )
    fr.output(
        "chi",
        chi_rad,
        dim=(1,),
        unit="rad",
        description="NED ground-velocity course, north toward east",
    )
    fr.output(
        "acceleration_body",
        acc,
        dim=(3,),
        unit="m/s^2",
        description="Acceleration in body frame",
    )
    fr.output(
        "angular_acceleration_body",
        domega,
        dim=(3,),
        unit="rad/s^2",
        description="Angular acceleration",
    )

    fr.dynamics(
        {
            pos_ned: vel_ned,
            vel_body: acc,
            rotation_matrix: omega_body,
            omega_body: domega,
        }
    )
