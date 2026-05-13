"""Quadrotor motor, aerodynamic, and force helper blocks.

The motor dynamics are separated from aerodynamic force/moment generation so
the system topology can compose gravity and future force models explicitly.
"""

from __future__ import annotations

from typing import Type

import numpy as np
from fly_ruler_core import (
    Block,
    BlockConfig,
    BlockDefinition,
    ConfiglessBlock,
    MathBackend,
    Symbol,
    SymbolGroup,
    System,
)
from fly_ruler_std.libs.rotation import Quaternion
from pydantic import Field


class QuadRotorConfig(BlockConfig):
    """Quadrotor motor and aerodynamic configuration.

    所有物理参数默认值来自源 quad 项目的 ``config.toml``.
    """

    # PWM -> RPM 查表
    pwm_to_rpm_breakpoints: list[float] = Field(
        default=[
            1301.0,
            1347.0,
            1402.0,
            1459.0,
            1522.0,
            1591.0,
            1661.0,
            1702.0,
            1778.0,
            1932.0,
        ],
    )
    pwm_to_rpm_values: list[float] = Field(
        default=[
            2847.0,
            3689.0,
            4585.0,
            5400.0,
            6400.0,
            7000.0,
            7800.0,
            8222.0,
            9300.0,
            10700.0,
        ],
    )

    # RPM -> 推力 查表
    rpm_to_thrust_breakpoints: list[float] = Field(
        default=[
            2847.0,
            3689.0,
            4585.0,
            5400.0,
            6400.0,
            7000.0,
            7800.0,
            8222.0,
            9300.0,
            10700.0,
        ],
    )
    rpm_to_thrust_values: list[float] = Field(
        default=[
            0.6664,
            1.4308,
            2.3422,
            3.3418,
            4.9098,
            5.929,
            7.399,
            7.6244,
            10.976,
            13.72,
        ],
    )

    # 电机一阶模型
    motor_time_constant: float = 0.02
    initial_rpm: float = 5271.2117152035735

    # PWM 映射与饱和
    cmd_min: float = -1.0
    cmd_max: float = 1.0
    pwm_min: float = 1000.0
    pwm_max: float = 2000.0
    pwm_saturation_min: float = 0.0
    pwm_saturation_max: float = 2400.0

    # 推力饱和
    thrust_saturation_max: float = 13.72

    # 力矩几何
    arm_length: float = 0.205
    rpm_to_rads_gain: float = 0.104719755119660
    z_torque_coefficient: float = 1.779e-07
    motor_directions: list[float] = [1.0, 1.0, -1.0, -1.0]

    # 气动阻力
    drag_coefficient: float = 0.073


class QuadRotorMotor(Block[QuadRotorConfig, Symbol]):
    """四旋翼电机一阶动力学 Block.

    端口:
        输入  motor_cmds   (4,)  [-1, 1] 归一化电机指令
        输出  motor_rpms_out (4,)  电机转速测量 (RPM)
        状态  motor_rpms   (4,)  电机转速 (RPM)
    """

    Config = QuadRotorConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "quad_rotor",
        *,
        parent: System,
        config: QuadRotorConfig,
    ):
        super().__init__(
            backend,
            name,
            config=config,
            parent=parent,
        )

        # 预创建一维查表插值器（数值数组，backend 无关）
        self._pwm_to_rpm_interp = backend.create_interpolator(
            [np.array(config.pwm_to_rpm_breakpoints, dtype=np.float64)],
            np.array(config.pwm_to_rpm_values, dtype=np.float64),
            method="linear",
        )

    @classmethod
    def define(cls, config: QuadRotorConfig) -> BlockDefinition:
        return (
            BlockDefinition()
            .declare_input(
                "motor_cmds", dim=(4,), desc="Normalized motor commands [-1, 1]"
            )
            .declare_output(
                "motor_rpms_out", dim=(4,), desc="Motor RPMs (measured)", source="state"
            )
            .declare_state("motor_rpms", dim=(4,), desc="Motor RPMs")
        )

    def compute_derivatives(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup[Symbol]:
        """计算状态导数."""
        backend = self.backend
        cfg = self.config

        motor_cmds = u.motor_cmds
        motor_rpms = x.motor_rpms

        pwm = (motor_cmds - cfg.cmd_min) * (cfg.pwm_max - cfg.pwm_min) / (
            cfg.cmd_max - cfg.cmd_min
        ) + cfg.pwm_min
        pwm = backend.clip(pwm, cfg.pwm_saturation_min, cfg.pwm_saturation_max)

        target_rpms_list: list[Symbol] = []
        for i in range(4):
            pwm_i = backend.get_at(pwm, i)
            rpm_i = self._pwm_to_rpm_interp([pwm_i])
            target_rpms_list.append(rpm_i)
        target_rpms = backend.vector(target_rpms_list)

        drpm = (target_rpms - motor_rpms) / cfg.motor_time_constant

        return SymbolGroup(
            motor_rpms=drpm,
        )

    def constrain_continuous_states(
        self,
        t: Symbol,
        x: SymbolGroup[Symbol],
        xd: SymbolGroup[Symbol],
        u: SymbolGroup[Symbol],
        p: SymbolGroup[Symbol],
    ) -> SymbolGroup[Symbol]:
        """RPM 下限饱和为 0（电机不反转）."""
        backend = self.backend
        return SymbolGroup(
            motor_rpms=backend.max(x.motor_rpms, 0.0),
        )


class QuadRotorAerodynamics(Block[QuadRotorConfig, Symbol]):
    """四旋翼气动力/力矩 Block.

    端口:
        输入  motor_rpms   (4,)  电机转速 (RPM)
        输入  vel_body     (3,)  机体系速度 (m/s)
        输出  force_body   (3,)  机体系气动力 (N)
        输出  moment_body  (3,)  机体系气动力矩 (N·m)
    """

    Config = QuadRotorConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "quad_aerodynamics",
        *,
        parent: System,
        config: QuadRotorConfig,
    ):
        super().__init__(
            backend,
            name,
            config=config,
            parent=parent,
        )
        self._rpm_to_thrust_interp = backend.create_interpolator(
            [np.array(config.rpm_to_thrust_breakpoints, dtype=np.float64)],
            np.array(config.rpm_to_thrust_values, dtype=np.float64),
            method="linear",
        )

    @classmethod
    def define(cls, config: QuadRotorConfig) -> BlockDefinition:
        return (
            BlockDefinition()
            .declare_input("motor_rpms", dim=(4,), desc="Motor RPMs")
            .declare_input("vel_body", dim=(3,), desc="Velocity in body frame (m/s)")
            .declare_output(
                "force_body",
                dim=(3,),
                desc="Aerodynamic force in body frame (N)",
                source="input",
            )
            .declare_output(
                "moment_body",
                dim=(3,),
                desc="Aerodynamic moment in body frame (N·m)",
                source="input",
            )
        )

    def compute_input_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup[Symbol]:
        """计算 input-dependent 输出（force_body, moment_body）"""
        backend = self.backend
        cfg = self.config

        vel_body = u.vel_body
        motor_rpms = u.motor_rpms

        thrusts_list: list[Symbol] = []
        for i in range(4):
            rpm_i = backend.get_at(motor_rpms, i)
            thrust_i = self._rpm_to_thrust_interp([rpm_i])
            thrust_i = backend.clip(thrust_i, 0.0, cfg.thrust_saturation_max)
            thrusts_list.append(thrust_i)
        thrusts = backend.vector(thrusts_list)

        total_thrust_z = -backend.sum(thrusts)
        motor_forces = backend.vector([0.0, 0.0, total_thrust_z])

        r = cfg.arm_length
        s45 = float(np.sin(np.pi / 4.0))

        t0 = backend.get_at(thrusts, 0)
        t1 = backend.get_at(thrusts, 1)
        t2 = backend.get_at(thrusts, 2)
        t3 = backend.get_at(thrusts, 3)

        mb_x = -s45 * r * t0 + s45 * r * t1 + s45 * r * t2 - s45 * r * t3
        mb_y = s45 * r * t0 - s45 * r * t1 + s45 * r * t2 - s45 * r * t3

        total_torque_z = backend.scalar(0.0)
        for i in range(4):
            rpm_i = backend.get_at(motor_rpms, i)
            total_torque_z = total_torque_z + (
                rpm_i
                * cfg.rpm_to_rads_gain
                * cfg.z_torque_coefficient
                * cfg.motor_directions[i]
            )

        motor_moments = backend.vector([mb_x, mb_y, total_torque_z])

        drag_force = -vel_body * backend.abs(vel_body) * cfg.drag_coefficient * 0.5

        force_body = drag_force + motor_forces
        moment_body = motor_moments

        return SymbolGroup(
            force_body=force_body,
            moment_body=moment_body,
        )


class GravityForce(ConfiglessBlock[Symbol]):
    """Convert NED gravity acceleration to body-frame force."""

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "gravity_force",
        *,
        parent: System,
        config: BlockConfig | None = None,
    ):
        super().__init__(backend, name=name, parent=parent, config=config)

    @classmethod
    def define(cls, config) -> BlockDefinition:
        return (
            BlockDefinition()
            .declare_input("g_ned", dim=(3,), desc="Gravity acceleration in NED")
            .declare_input(
                "quat",
                dim=(4,),
                desc="Quaternion from body frame to NED frame",
            )
            .declare_output(
                "force_body",
                dim=(3,),
                desc="Gravity force in body frame (N)",
                source="input",
            )
            .declare_param("mass", dim=(1,), desc="Vehicle mass (kg)", default=[1.0])
        )

    def compute_input_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup[Symbol]:
        backend = self.backend
        q_nb = Quaternion.conjugate(backend, u.quat)
        g_body = Quaternion.rotate_vector(backend, q_nb, u.g_ned)
        force_body = g_body * backend.get_at(p.mass, 0)
        return SymbolGroup(force_body=force_body)


class BodyForceSum(ConfiglessBlock[Symbol]):
    """Sum aerodynamic and gravity forces in the body frame."""

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "body_force_sum",
        *,
        parent: System,
        config: BlockConfig | None = None,
    ):
        super().__init__(backend, name=name, parent=parent, config=config)

    @classmethod
    def define(cls, config) -> BlockDefinition:
        return (
            BlockDefinition()
            .declare_input("force_a", dim=(3,), desc="First body-frame force")
            .declare_input("force_b", dim=(3,), desc="Second body-frame force")
            .declare_output(
                "force_body",
                dim=(3,),
                desc="Summed body-frame force",
                source="input",
            )
        )

    def compute_input_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup[Symbol]:
        return SymbolGroup(force_body=u.force_a + u.force_b)
