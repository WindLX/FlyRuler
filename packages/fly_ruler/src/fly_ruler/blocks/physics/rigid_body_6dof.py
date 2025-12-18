from typing import Type

from fly_ruler.core import MathBackend, Mou, Block, BlockDefinition, BlockConfig
from fly_ruler.libs.rotation import Quaternion
from fly_ruler.libs.coordinates import (
    TransformState,
    CoordinateTransformer,
    Frame,
    body_vel_to_flight_path,
    ned_position_to_geodetic,
)
from ..registry import register


class _RigidBody6DOFConfig(BlockConfig):
    enable_external_mass: bool = False


@register(category="Physics")
class RigidBody6DOF(Block[Mou, _RigidBody6DOFConfig]):
    """
    六自由度刚体动力学模型 Block。
    模拟飞行器在三维空间中的位置和姿态变化。

    状态变量:
        pos_ned: 位置向量 [x, y, z] (NED 系)
        vel_body: 速度向量 [u, v, w] (机体系)
        quat: 四元数 [q0, q1, q2, q3] (机体系相对于 NED 系)
        omega_body: 角速度向量 [p, q, r] (机体系)

    输入变量:
        force_body: 力矢量 [Fx, Fy, Fz] (机体系)
        moment_body: 力矩矢量 [Mx, My, Mz] (机体系)
    """

    Config = _RigidBody6DOFConfig

    def __init__(
        self,
        backend: Type[MathBackend[Mou]],
        name: str = "rigid_body_6dof",
        *,
        config: _RigidBody6DOFConfig,
    ):
        super().__init__(backend, name, is_direct_feedthrough=False, config=config)

    @classmethod
    def define(cls, config: _RigidBody6DOFConfig) -> BlockDefinition:
        bd = BlockDefinition()

        # 声明端口
        bd.declare_input(
            "force_body", shape=(3,), unit="N", desc="Force in body frame"
        ).declare_input(
            "moment_body", shape=(3,), unit="N*m", desc="Moment in body frame"
        )

        bd.declare_output(
            "pos_ned", shape=(3,), unit="m", desc="Position in NED frame"
        ).declare_output(
            "vel_body", shape=(3,), unit="m/s", desc="Velocity in body frame"
        ).declare_output(
            "quat",
            shape=(4,),
            unit="dimensionless",
            desc="Quaternion representing orientation (body frame relative to NED frame)",
        ).declare_output(
            "omega_body",
            shape=(3,),
            unit="rad/s",
            desc="Angular velocity in body frame",
        ).declare_output(
            "pos_lla", shape=(3,), unit="deg,m", desc="Position in LLA"
        ).declare_output(
            "velocity_ned", shape=(3,), unit="m/s", desc="Velocity in NED frame"
        ).declare_output(
            "euler_angles",
            shape=(3,),
            unit="rad",
            desc="Euler angles (roll, pitch, yaw)",
        ).declare_output(
            "DCM",
            shape=(3, 3),
            unit="dimensionless",
            desc="Direction Cosine Matrix (Body to NED)",
        ).declare_output(
            "gamma_rad", shape=(1,), unit="rad", desc="Flight path angle"
        ).declare_output(
            "chi_rad", shape=(1,), unit="rad", desc="Course angle"
        ).declare_output(
            "acceleration_body",
            shape=(3,),
            unit="m/s^2",
            desc="Acceleration in body frame",
        ).declare_output(
            "angular_acceleration_body",
            shape=(3,),
            unit="rad/s^2",
            desc="Angular acceleration in body frame",
        )

        # 声明状态
        bd.declare_state(
            "pos_ned", shape=(3,), unit="m", desc="Position in NED frame"
        ).declare_state(
            "vel_body", shape=(3,), unit="m/s", desc="Velocity in body frame"
        ).declare_state(
            "quat",
            shape=(4,),
            unit="dimensionless",
            desc="Orientation quaternion (body relative to NED)",
            manifold="quaternion",
        ).declare_state(
            "omega_body",
            shape=(3,),
            unit="rad/s",
            desc="Angular velocity in body frame",
        )

        # 声明参数
        if config.enable_external_mass:
            bd.declare_input(
                "mass", shape=(1,), unit="kg", desc="Mass of the vehicle"
            ).declare_input(
                "inertia", shape=(3, 3), unit="kg*m^2", desc="Inertia matrix"
            ).declare_input(
                "inertia_inv",
                shape=(3, 3),
                unit="1/(kg*m^2)",
                desc="Inverse of inertia matrix",
            )
        else:
            bd.declare_param(
                "mass", shape=(1,), unit="kg", desc="Mass of the vehicle"
            ).declare_param(
                "inertia", shape=(3, 3), unit="kg*m^2", desc="Inertia matrix"
            ).declare_param(
                "inertia_inv",
                shape=(3, 3),
                unit="1/(kg*m^2)",
                desc="Inverse of inertia matrix",
            )

        bd.declare_param(
            "ref_lla", shape=(3,), unit="deg,m", default=(0, 0, 0), desc="Reference LLA"
        ).declare_param(
            "init_pos_ned",
            shape=(3,),
            unit="m",
            default=(0, 0, 0),
            desc="Initial position in NED",
        ).declare_param(
            "init_vel_body",
            shape=(3,),
            unit="m/s",
            default=(0, 0, 0),
            desc="Initial velocity in body frame",
        ).declare_param(
            "init_euler_angles",
            shape=(3,),
            unit="rad",
            default=(0, 0, 0),
            desc="Initial orientation Euler angles (roll, pitch, yaw) in radians",
        ).declare_param(
            "init_omega_body",
            shape=(3,),
            unit="rad/s",
            default=(0, 0, 0),
            desc="Initial angular velocity in body frame",
        )
        return bd

    def initialize(self, p: dict[str, Mou]) -> dict[str, dict[str, Mou]]:
        init_quat = Quaternion.from_euler(self.backend, p["init_euler_angles"])

        return {
            "x": {
                "pos_ned": p["init_pos_ned"],
                "vel_body": p["init_vel_body"],
                "quat": init_quat,
                "omega_body": p["init_omega_body"],
            },
        }

    def compute_derivatives(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ) -> dict[str, Mou]:
        backend = self.backend

        # 提取状态变量
        vel_body = x["vel_body"]
        quat = x["quat"]
        omega_body = x["omega_body"]

        # 提取输入变量
        force_body = u["force_body"]
        moment_body = u["moment_body"]

        # 提取参数
        mass = p["mass"]
        inertia = p["inertia"]
        inertia_inv = p["inertia_inv"]

        # 计算位置导数 (速度在 NED 系下)
        transformer = CoordinateTransformer(backend)
        vel_ned = transformer.transform(
            vel_body, Frame.BODY, Frame.NED, TransformState(q_bn=quat)
        )
        dpos_ned = vel_ned

        # 计算速度导数 (加速度在机体系下)
        acc_body = force_body / mass - backend.cross(omega_body, vel_body)
        dvel_body = acc_body

        # 计算四元数导数
        dquat = Quaternion.derivative(backend, quat, omega_body)

        # 计算角速度导数
        domega_body = inertia_inv @ (
            moment_body - backend.cross(omega_body, inertia @ omega_body)
        )

        return {
            "pos_ned": dpos_ned,
            "vel_body": dvel_body,
            "quat": dquat,
            "omega_body": domega_body,
        }

    def compute_outputs(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ) -> dict[str, Mou]:
        backend = self.backend

        pos_ned = x["pos_ned"]
        vel_body = x["vel_body"]
        quat = x["quat"]
        omega_body = x["omega_body"]

        ref_lla = p["ref_lla"]

        dx = self.compute_derivatives(t, x, xd, u, p)
        acceleration_body = dx["vel_body"]
        angular_acceleration_body = dx["omega_body"]

        transformer = CoordinateTransformer(backend)

        pos_lla = ned_position_to_geodetic(backend, pos_ned, ref_lla)
        euler_angles = Quaternion.to_euler(backend, quat)
        DCM = Quaternion.to_dcm(backend, quat)
        vel_ned = transformer.transform(
            vel_body, Frame.BODY, Frame.NED, TransformState(q_bn=quat)
        )
        gamma_rad, chi_rad = body_vel_to_flight_path(backend, vel_body)

        return {
            "pos_ned": pos_ned,
            "vel_body": vel_body,
            "quat": quat,
            "omega_body": omega_body,
            "pos_lla": pos_lla,
            "velocity_ned": vel_ned,
            "euler_angles": euler_angles,
            "DCM": DCM,
            "gamma_rad": gamma_rad,
            "chi_rad": chi_rad,
            "acceleration_body": acceleration_body,
            "angular_acceleration_body": angular_acceleration_body,
        }
