"""平直 NED 地面上的刚体接触点模型。"""

from __future__ import annotations

import re

import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel, Field, field_validator, model_validator


class GroundContactPointConfig(BaseModel):
    """相对质心（FRD 机体系）的一个轮、滑橇或着陆接触点。"""

    name: str
    """接触点名称，必须是合法的 FlyRuler 组件名。"""
    point_body: list[float]
    """接触点在 FRD 机体系下的坐标 `[x, y, z]`，单位 m。"""
    normal_stiffness: float = Field(gt=0.0)
    """法向接触刚度，必须为正数，单位 N/m。"""
    normal_damping: float = Field(ge=0.0)
    """法向接触阻尼，必须非负。"""
    rolling_resistance_coefficient: float = Field(default=0.02, ge=0.0)
    """滚动阻力系数，默认 0.02，必须非负。"""
    lateral_friction_coefficient: float = Field(default=0.5, ge=0.0)
    """侧向摩擦系数，默认 0.5，必须非负。"""
    max_normal_force: float = Field(gt=0.0)
    """法向力上限，必须为正数，单位 N。"""

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        """校验接触点名称是合法的 FlyRuler 组件名。

        Args:
            value: 待校验的名称。

        Returns:
            str: 校验通过后原样返回的名称。

        Raises:
            ValueError: 名称不匹配 `[A-Za-z_][A-Za-z0-9_]*` 时抛出。
        """
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value) is None:
            raise ValueError("contact name must be a valid FlyRuler component name")
        return value

    @field_validator("point_body")
    @classmethod
    def validate_point_body(cls, value: list[float]) -> list[float]:
        """校验接触点坐标是 3 个有限浮点数。

        Args:
            value: 待校验的 FRD 坐标列表。

        Returns:
            list[float]: 校验通过后原样返回的坐标列表。

        Raises:
            ValueError: 元素个数不是 3 或存在非有限值时抛出。
        """
        point = np.asarray(value, dtype=np.float64)
        if point.shape != (3,) or not np.all(np.isfinite(point)):
            raise ValueError("point_body must contain 3 finite FRD coordinates")
        return value


class GroundContactConfig(BaseModel):
    """平直地面子系统的编译期开关与接触数据。"""

    enabled: bool = False
    """是否启用地面接触，为 `False` 时法向力与接触计数恒为 0。"""
    ground_down: float = 0.0
    """地面在 NED 系下的 Down 坐标，单位 m。"""
    friction_velocity_scale: float = Field(default=0.1, gt=0.0)
    """摩擦速度正则化尺度，必须为正数，单位 m/s。"""
    contacts: list[GroundContactPointConfig]
    """接触点配置列表，至少一个且名称互不重复。"""

    @model_validator(mode="after")
    def validate_ground(self) -> "GroundContactConfig":
        """校验地面标量有限、接触点非空且名称唯一。

        Returns:
            GroundContactConfig: 校验通过后的配置对象自身。

        Raises:
            ValueError: `ground_down` 非有限、接触点为空或名称重复时抛出。
        """
        if not np.isfinite(self.ground_down):
            raise ValueError("ground_down must be finite")
        if not self.contacts:
            raise ValueError("at least one ground contact is required")
        names = [contact.name for contact in self.contacts]
        if len(names) != len(set(names)):
            raise ValueError("ground contact names must be unique")
        return self


def solve_static_ground_pose(
    cfg: GroundContactConfig,
    weight: float,
) -> np.ndarray:
    """求解静力支撑下的位姿。

    Args:
        cfg: 地面接触配置，必须已启用且至少包含 3 个接触点。
        weight: 飞行器重量，单位 N，必须为正且有限。

    Returns:
        np.ndarray: 长度为 3 的位姿 `[down, roll, pitch]`，单位 m 与 rad。

    Raises:
        ValueError: 未启用接触、接触点少于 3 个、重量非正、支撑多边形
            退化、质心落在支撑多边形外、静载超过法向力上限、雅可比
            奇异或迭代不收敛时抛出。
    """

    if not cfg.enabled:
        raise ValueError("ground contact must be enabled for static initialization")
    if len(cfg.contacts) < 3:
        raise ValueError(
            "static ground-pose initialization requires at least 3 contacts"
        )
    if not np.isfinite(weight) or weight <= 0.0:
        raise ValueError("weight must be positive and finite")

    points = np.asarray(
        [contact.point_body for contact in cfg.contacts], dtype=np.float64
    )
    support_matrix = np.vstack([np.ones(len(cfg.contacts)), points[:, 0], points[:, 1]])
    if np.linalg.matrix_rank(support_matrix) < 3:
        raise ValueError("contact points do not form a stable support polygon")
    stiffness = np.asarray(
        [contact.normal_stiffness for contact in cfg.contacts], dtype=np.float64
    )
    pose_matrix = np.column_stack(
        [np.ones(len(cfg.contacts)), points[:, 1], -points[:, 0]]
    )
    offset = points[:, 2] - cfg.ground_down
    equilibrium_matrix = support_matrix @ (stiffness[:, None] * pose_matrix)
    equilibrium_rhs = np.array([weight, 0.0, 0.0]) - support_matrix @ (
        stiffness * offset
    )
    linear_pose = np.linalg.solve(equilibrium_matrix, equilibrium_rhs)
    static_loads = stiffness * (pose_matrix @ linear_pose + offset)
    max_forces = np.asarray(
        [contact.max_normal_force for contact in cfg.contacts], dtype=np.float64
    )
    if np.any(static_loads <= 0.0):
        raise ValueError("center of mass lies outside the contact support polygon")
    if np.any(static_loads >= max_forces):
        raise ValueError("static contact load reaches max_normal_force")
    pose = np.array([linear_pose[0], linear_pose[1], linear_pose[2]])
    length_scale = max(float(np.max(np.linalg.norm(points, axis=1))), 1.0)

    def residual(candidate: np.ndarray) -> np.ndarray:
        down, roll, pitch = candidate
        cr, sr = np.cos(roll), np.sin(roll)
        cp, sp = np.cos(pitch), np.sin(pitch)
        dcm = np.array(
            [
                [cp, sr * sp, cr * sp],
                [0.0, cr, -sr],
                [-sp, sr * cp, cr * cp],
            ]
        )
        total_moment = np.zeros(3)
        normal_sum = 0.0
        for point, contact in zip(points, cfg.contacts, strict=True):
            point_down = down + (dcm @ point)[2]
            penetration = max(point_down - cfg.ground_down, 0.0)
            normal_force = np.clip(
                contact.normal_stiffness * penetration,
                0.0,
                contact.max_normal_force,
            )
            force_body = dcm.T @ np.array([0.0, 0.0, -normal_force])
            normal_sum += normal_force
            total_moment += np.cross(point, force_body)
        return np.array(
            [
                (normal_sum - weight) / weight,
                total_moment[0] / (weight * length_scale),
                total_moment[1] / (weight * length_scale),
            ]
        )

    for _ in range(20):
        value = residual(pose)
        if np.linalg.norm(value, ord=np.inf) < 1.0e-10:
            return pose
        jacobian = np.column_stack(
            [
                (residual(pose + np.eye(3)[axis] * 1.0e-6) - value) / 1.0e-6
                for axis in range(3)
            ]
        )
        try:
            delta = np.linalg.solve(jacobian, -value)
        except np.linalg.LinAlgError as error:
            raise ValueError("static ground-pose Jacobian is singular") from error
        pose += delta
        if np.linalg.norm(delta, ord=np.inf) < 1.0e-12:
            break
    raise ValueError("static ground-pose solve did not converge")


@fr.block
def GroundContactPoint(
    cfg: GroundContactPointConfig,
    friction_velocity_scale: float,
    enabled: bool,
) -> None:
    """构造单个接触点的法向支撑与水平摩擦力 Block。

    Args:
        cfg: 该接触点的几何与力学配置。
        friction_velocity_scale: 摩擦速度正则化尺度，单位 m/s。
        enabled: 是否启用接触，为 `False` 时法向力与接触标志恒为 0。

    Note:
        输入为质心 NED 位置 `position`、机体系速度 `velocity_body`、
        体到 NED 的 `dcm`、机体系角速度 `omega_body` 与地面 Down 坐标
        `ground_down`。法向力由穿透量与闭合速度经刚度、阻尼计算并截断
        到 `max_normal_force`；摩擦力按水平速度分解为纵向滚动阻力与
        侧向摩擦。输出 `force_body`、`moment_body`、`penetration`、
        `normal_force`、`longitudinal_force`、`lateral_force` 与
        `contact`。

    Examples:
        ```python
        cfg = GroundContactPointConfig(
            name="nose",
            point_body=[2.0, 0.0, 0.5],
            normal_stiffness=1.0e5,
            normal_damping=1.0e3,
            max_normal_force=1.0e5,
        )
        contact = GroundContactPoint(cfg, 0.1, True, name="nose")
        ```
    """

    position = fr.input(
        "position", (3,), unit="m", description="Center-of-mass NED position"
    )
    velocity_body = fr.input(
        "velocity_body", (3,), unit="m/s", description="Center-of-mass FRD velocity"
    )
    dcm = fr.input("dcm", (3, 3), description="Body-FRD to NED DCM")
    omega_body = fr.input("omega_body", (3,), unit="rad/s")
    ground_down = fr.input("ground_down", (1,), unit="m")

    point_body = fr.math.vector(cfg.point_body)
    point_ned = position + dcm @ point_body
    point_velocity_body = velocity_body + fr.math.cross(omega_body, point_body)
    point_velocity_ned = dcm @ point_velocity_body

    penetration = fr.math.max(point_ned[2] - ground_down[0], 0.0)
    closing_speed = fr.math.max(point_velocity_ned[2], 0.0)
    if enabled:
        normal_force = fr.math.if_else(
            penetration > 0.0,
            fr.math.clip(
                cfg.normal_stiffness * penetration + cfg.normal_damping * closing_speed,
                0.0,
                cfg.max_normal_force,
            ),
            0.0,
        )
        contact = fr.math.if_else(penetration > 0.0, 1.0, 0.0)
    else:
        normal_force = penetration * 0.0
        contact = penetration * 0.0

    # Project body +X onto the horizontal NED plane. Its norm is regularized
    # because the horizontal direction is undefined for a vertical body axis.
    forward_ned = dcm @ fr.math.vector([1.0, 0.0, 0.0])
    forward_horizontal = fr.math.vector([forward_ned[0], forward_ned[1], 0.0])
    forward_horizontal = forward_horizontal / fr.math.smooth_norm(
        forward_horizontal, epsilon=1.0e-6
    )
    right_horizontal = fr.math.vector(
        [-forward_horizontal[1], forward_horizontal[0], 0.0]
    )
    longitudinal_speed = fr.math.sum(point_velocity_ned * forward_horizontal)
    lateral_speed = fr.math.sum(point_velocity_ned * right_horizontal)
    friction_speed = fr.math.sqrt(
        longitudinal_speed**2 + lateral_speed**2 + friction_velocity_scale**2
    )
    longitudinal_force = (
        -cfg.rolling_resistance_coefficient
        * normal_force
        * longitudinal_speed
        / friction_speed
    )
    lateral_force = (
        -cfg.lateral_friction_coefficient
        * normal_force
        * lateral_speed
        / friction_speed
    )
    force_ned = (
        longitudinal_force * forward_horizontal
        + lateral_force * right_horizontal
        + fr.math.vector([0.0, 0.0, -normal_force])
    )
    force_body = dcm.T @ force_ned

    fr.output("force_body", force_body, dim=(3,), unit="N")
    fr.output(
        "moment_body",
        fr.math.cross(point_body, force_body),
        dim=(3,),
        unit="N*m",
    )
    fr.output("penetration", fr.math.vector([penetration]), dim=(1,), unit="m")
    fr.output("normal_force", fr.math.vector([normal_force]), dim=(1,), unit="N")
    fr.output(
        "longitudinal_force", fr.math.vector([longitudinal_force]), dim=(1,), unit="N"
    )
    fr.output("lateral_force", fr.math.vector([lateral_force]), dim=(1,), unit="N")
    fr.output(
        "contact",
        fr.math.vector([contact]),
        dim=(1,),
    )


@fr.block
def _ground_plane_parameters(ground_down: float) -> None:
    """把平直跑道位置导出为运行时参数。

    Args:
        ground_down: 无限水平跑道的 NED Down 坐标，单位 m。

    Note:
        参数 `ground_down` 的默认值取入参，输出 `value` 为其信号。

    Examples:
        ```python
        params = _ground_plane_parameters(0.0, name="params")
        ```
    """

    value = fr.param(
        "ground_down",
        (1,),
        default=[ground_down],
        unit="m",
        description="Infinite horizontal runway NED Down coordinate",
    )
    fr.output("value", value, dim=(1,), unit="m")


@fr.system
def GroundContact(cfg: GroundContactConfig) -> None:
    """聚合并配置任意数量的轮、滑橇或着陆接触点。

    Args:
        cfg: 地面接触配置，含启用开关、摩擦尺度与接触点列表。

    Note:
        输入为质心 NED 位置 `position`、机体系速度 `velocity_body`、
        体到 NED 的 `dcm` 与机体系角速度 `omega_body`。每个接触点实例
        以配置中的 `name` 命名。导出 `force_body`、`moment_body`、
        `penetrations`、`normal_forces`、`longitudinal_forces`、
        `lateral_forces` 与 `contact_count`。
    """

    position = fr.input("position", (3,), unit="m")
    velocity_body = fr.input("velocity_body", (3,), unit="m/s")
    dcm = fr.input("dcm", (3, 3))
    omega_body = fr.input("omega_body", (3,), unit="rad/s")
    params = _ground_plane_parameters(cfg.ground_down, name="params")

    force_body = fr.math.vector([0.0, 0.0, 0.0])
    moment_body = fr.math.vector([0.0, 0.0, 0.0])
    penetrations = []
    normal_forces = []
    longitudinal_forces = []
    lateral_forces = []
    contact_count = position[0] * 0.0
    for contact_cfg in cfg.contacts:
        contact = GroundContactPoint(
            contact_cfg,
            cfg.friction_velocity_scale,
            cfg.enabled,
            name=contact_cfg.name,
        )
        position >> contact.position
        velocity_body >> contact.velocity_body
        dcm >> contact.dcm
        omega_body >> contact.omega_body
        params.value >> contact.ground_down
        force_body = force_body + contact.force_body
        moment_body = moment_body + contact.moment_body
        penetrations.append(contact.penetration[0])
        normal_forces.append(contact.normal_force[0])
        longitudinal_forces.append(contact.longitudinal_force[0])
        lateral_forces.append(contact.lateral_force[0])
        contact_count = contact_count + contact.contact[0]

    fr.export(
        force_body=force_body,
        moment_body=moment_body,
        penetrations=fr.math.vector(penetrations),
        normal_forces=fr.math.vector(normal_forces),
        longitudinal_forces=fr.math.vector(longitudinal_forces),
        lateral_forces=fr.math.vector(lateral_forces),
        contact_count=fr.math.vector([contact_count]),
    )


__all__ = [
    "GroundContactPointConfig",
    "GroundContactConfig",
    "solve_static_ground_pose",
    "GroundContactPoint",
    "GroundContact",
]
