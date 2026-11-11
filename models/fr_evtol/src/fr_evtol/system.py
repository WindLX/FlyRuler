"""eVTOL 系统装配入口。

把根输入接入执行机构，并复用 std 刚体六自由度方程导出状态。机体力与力矩暂由
调用方以根输入提供，推进与气动力块尚未接入，因此还不能做完整的六自由度闭环
仿真。
"""

from __future__ import annotations

from fly_ruler_core import api as fr
from fly_ruler_std.blocks.physics import RigidBody6DOFConfig, RigidBody6DOFQuaternion

from .blocks import eVTOLActuator
from .config import eVTOLConfig

_DEFAULT_CONFIG = eVTOLConfig.default()


@fr.system
def eVTOLSystem(config: eVTOLConfig = _DEFAULT_CONFIG) -> None:
    """装配 eVTOL 骨架系统，导出刚体状态与执行机构实际位置。

    Args:
        config: 模型配置，默认取模块级 `_DEFAULT_CONFIG`，提供机体质量、
            惯量、控制限幅与初始条件。

    Note:
        根输入：
        - `u`：`(4,)`，顺序为 [thrust_N, ele_rad, ail_rad, rud_rad]，接入
          `actuator.command`。
        - `force_body`：`(3,)`，FRD 机体力 `[F_x, F_y, F_z]`，单位 N。
        - `moment_body`：`(3,)`，FRD 机体力矩 `[L, M, N]`，单位 N·m。

        `force_body` 与 `moment_body` 直接接入 `eom`。推进与气动力块尚未实现，
        执行机构的 `position_out` 已导出但还没有映射成刚体载荷，因此当前由调用
        方显式提供机体力与力矩，才能编译并推进刚体状态。
    """

    _u = fr.input(
        "u",
        dim=(4,),
        description="Control input: [thrust_N, ele_rad, ail_rad, rud_rad]",
    )
    _force_body = fr.input(
        "force_body",
        dim=(3,),
        unit="N",
        description="External body-axis force in FRD: [F_x, F_y, F_z]",
    )
    _moment_body = fr.input(
        "moment_body",
        dim=(3,),
        unit="N*m",
        description="External body-axis moment in FRD: [L, M, N]",
    )

    # Create the actuator block
    actuator = eVTOLActuator(config.limits, name="actuator")

    # Create the rigid body 6DOF block
    eom = RigidBody6DOFQuaternion(
        "eom",
        RigidBody6DOFConfig(
            enable_geodetic_output=False,
            mass=config.constants.mass,
            inertia=config.constants.inertia,
            inertia_inv=config.constants.inertia_inv,
        ),
    )

    # 控制输入接入执行机构；执行机构输出已导出，待推进/气动块接入后再映射成载荷。
    _u >> actuator.command

    # 推进与气动力块尚未实现，机体力与力矩暂由调用方以根输入提供。
    _force_body >> eom.force_body
    _moment_body >> eom.moment_body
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
    )
