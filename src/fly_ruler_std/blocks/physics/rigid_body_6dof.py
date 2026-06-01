from typing import Type

from fly_ruler_core import (
    Block,
    BlockConfig,
    BlockDefinition,
    MathBackend,
    Symbol,
    SymbolGroup,
    System,
)
from pydantic import Field

from fly_ruler_std.libs.coordinates import (
    CoordinateTransformer,
    Frame,
    TransformState,
    body_vel_to_flight_path,
    ned_position_to_geodetic,
)
from fly_ruler_std.libs.rotation import Quaternion

from ..registry import register


class _RigidBody6DOFConfig(BlockConfig):
    enable_external_mass: bool = False
    ref_lla: list[float] = Field(
        default=[0.0, 0.0, 0.0],
        description="Reference LLA [lat, lon, alt]",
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


@register(category="Physics")
class RigidBody6DOF(Block[_RigidBody6DOFConfig, Symbol]):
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
        backend: Type[MathBackend[Symbol]],
        name: str = "rigid_body_6dof",
        *,
        parent: System,
        config: _RigidBody6DOFConfig,
    ):
        super().__init__(
            backend,
            name=name,
            config=config,
            parent=parent,
        )

    @classmethod
    def define(cls, config: _RigidBody6DOFConfig) -> BlockDefinition:
        bd = BlockDefinition()

        # 声明端口
        bd.declare_input(
            "force_body", dim=(3,), unit="N", desc="Force in body frame"
        ).declare_input(
            "moment_body", dim=(3,), unit="N*m", desc="Moment in body frame"
        )

        bd.declare_output(
            "pos_ned_out",
            dim=(3,),
            unit="m",
            desc="Position in NED frame",
            source="state",
        ).declare_output(
            "vel_body_out",
            dim=(3,),
            unit="m/s",
            desc="Velocity in body frame",
            source="state",
        ).declare_output(
            "quat_out",
            dim=(4,),
            unit="dimensionless",
            desc="Quaternion (body frame relative to NED frame)",
            source="state",
        ).declare_output(
            "omega_body_out",
            dim=(3,),
            unit="rad/s",
            desc="Angular velocity in body frame",
            source="state",
        ).declare_output(
            "pos_lla", dim=(3,), unit="deg,m", desc="Position in LLA", source="state"
        ).declare_output(
            "velocity_ned",
            dim=(3,),
            unit="m/s",
            desc="Velocity in NED frame",
            source="state",
        ).declare_output(
            "euler_angles",
            dim=(3,),
            unit="rad",
            desc="Euler angles (roll, pitch, yaw)",
            source="state",
        ).declare_output(
            "DCM",
            dim=(3, 3),
            unit="dimensionless",
            desc="Direction Cosine Matrix (Body to NED)",
            source="state",
        ).declare_output(
            "gamma", dim=(1,), unit="rad", desc="Flight path angle", source="state"
        ).declare_output(
            "chi", dim=(1,), unit="rad", desc="Course angle", source="state"
        ).declare_output(
            "acceleration_body",
            dim=(3,),
            unit="m/s^2",
            desc="Acceleration in body frame",
            source="input",
        ).declare_output(
            "angular_acceleration_body",
            dim=(3,),
            unit="rad/s^2",
            desc="Angular acceleration in body frame",
            source="input",
        )

        # 声明状态
        bd.declare_state(
            "pos_ned", dim=(3,), unit="m", desc="Position in NED frame"
        ).declare_state(
            "vel_body", dim=(3,), unit="m/s", desc="Velocity in body frame"
        ).declare_state(
            "quat",
            dim=(4,),
            unit="dimensionless",
            desc="SO3 attitude stored as unit quaternion (body relative to NED)",
            manifold="SO3",
        ).declare_state(
            "omega_body",
            dim=(3,),
            unit="rad/s",
            desc="Angular velocity in body frame",
        )

        # 声明参数
        if config.enable_external_mass:
            bd.declare_input(
                "mass", dim=(1,), unit="kg", desc="Mass of the vehicle"
            ).declare_input(
                "inertia", dim=(3, 3), unit="kg*m^2", desc="Inertia matrix"
            ).declare_input(
                "inertia_inv",
                dim=(3, 3),
                unit="1/(kg*m^2)",
                desc="Inverse of inertia matrix",
            )
        else:
            bd.declare_param(
                "mass",
                dim=(1,),
                unit="kg",
                desc="Mass of the vehicle",
                default=config.mass,
            ).declare_param(
                "inertia",
                dim=(3, 3),
                unit="kg*m^2",
                desc="Inertia matrix",
                default=config.inertia,
            ).declare_param(
                "inertia_inv",
                dim=(3, 3),
                unit="1/(kg*m^2)",
                desc="Inverse of inertia matrix",
                default=config.inertia_inv,
            )

        bd.declare_param(
            "ref_lla",
            dim=(3,),
            unit="deg,m",
            desc="Reference LLA",
            default=config.ref_lla,
        )
        return bd

    def compute_state_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup[Symbol]:
        """计算 state-dependent 输出（自动透传 + 自定义计算）"""
        backend = self.backend

        vel_body = x.vel_body
        quat = x.quat
        pos_ned = x.pos_ned

        ref_lla = p.ref_lla
        pos_lla = ned_position_to_geodetic(backend, pos_ned, ref_lla)
        euler_angles = Quaternion.to_euler(backend, quat)
        DCM = Quaternion.to_dcm(backend, quat)
        gamma_rad, chi_rad = body_vel_to_flight_path(backend, vel_body)

        transformer = CoordinateTransformer(backend)
        vel_ned = transformer.transform(
            vel_body, Frame.BODY, Frame.NED, TransformState(q_bn=quat)
        )

        return SymbolGroup(
            pos_lla=pos_lla,
            velocity_ned=vel_ned,
            euler_angles=euler_angles,
            DCM=DCM,
            gamma_rad=gamma_rad,
            chi_rad=chi_rad,
        )

    def compute_input_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup[Symbol]:
        """计算 input-dependent 输出（依赖当前输入）"""
        backend = self.backend

        vel_body = x.vel_body
        omega_body = x.omega_body
        force_body = u.force_body
        moment_body = u.moment_body
        mass = p.mass
        inertia = p.inertia
        inertia_inv = p.inertia_inv

        acc_body = force_body / mass - backend.cross(omega_body, vel_body)
        domega_body = inertia_inv @ (
            moment_body - backend.cross(omega_body, inertia @ omega_body)
        )

        return SymbolGroup(
            acceleration_body=acc_body,
            angular_acceleration_body=domega_body,
        )

    def compute_derivatives(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup[Symbol]:
        """计算状态导数"""
        backend = self.backend

        vel_body = x.vel_body
        quat = x.quat
        omega_body = x.omega_body
        force_body = u.force_body
        moment_body = u.moment_body
        mass = p.mass
        inertia = p.inertia
        inertia_inv = p.inertia_inv

        transformer = CoordinateTransformer(backend)
        vel_ned = transformer.transform(
            vel_body, Frame.BODY, Frame.NED, TransformState(q_bn=quat)
        )
        dpos_ned = vel_ned

        acc_body = force_body / mass - backend.cross(omega_body, vel_body)
        dvel_body = acc_body

        domega_body = inertia_inv @ (
            moment_body - backend.cross(omega_body, inertia @ omega_body)
        )

        return SymbolGroup(
            pos_ned=dpos_ned,
            vel_body=dvel_body,
            quat=omega_body,
            omega_body=domega_body,
        )
