"""F-16 主机初态、后端原生输入与显式主机观测。"""

from dataclasses import dataclass

import numpy as np
from fly_ruler_core.runtime.backend import BuildValue
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_std.blocks.physics import solve_static_ground_pose
from fly_ruler_std.libs.units import Force, Length, Speed
from pydantic import BaseModel, ConfigDict

from .components.airdata import initial_lef
from .config import F16Config
from .layout import F16Paths

__all__ = [
    "F16InitialCondition",
    "build_initial_state",
    "build_ground_initial_state",
    "build_input",
    "Observation",
    "read_observation",
]


class F16InitialCondition(BaseModel):
    """由通用 pyf16 算例换算得到的默认 SI 初始条件。

    ``pos_ned`` 使用 NED，``vel_body`` 使用 FRD。欧拉角只是便于人工编辑的
    初始化形式；编译后的状态存的是 ``quat`` 属性给出的标量在前 body-to-NED
    四元数。

    Attributes:
        pos_ned: NED 位置 ``[m]``。
        vel_body: FRD 机体系速度 ``[m/s]``。
        euler: 欧拉角 ``[rad]``，顺序 ``[roll, pitch, yaw]``。
        omega_body: FRD 机体角速度 ``[rad/s]``。
        control: 初始控制 ``[thrust_N, elevator_rad, aileron_rad, rudder_rad]``。
        quat: 由 ``euler`` 换算的标量在前 body-to-NED 四元数 ``[w, x, y, z]``。
    """

    model_config = ConfigDict(frozen=True, extra="forbid", allow_inf_nan=False)
    """主机初值需有限、定长；状态不属于编译配置。"""
    pos_ned: tuple[float, float, float] = (0.0, 0.0, -Length.ft_to_m(10000.0))
    vel_body: tuple[float, float, float] = (Speed.fps_to_mps(500.0), 0.0, 0.0)
    euler: tuple[float, float, float] = (0.0, 0.0, 0.0)
    omega_body: tuple[float, float, float] = (0.0, 0.0, 0.0)
    control: tuple[float, float, float, float] = (Force.lbf_to_n(1000.0), 0.0, 0.0, 0.0)

    @property
    def quat(self) -> list[float]:
        """返回标量在前的 body-to-NED 四元数 ``[w, x, y, z]``。

        Returns:
            由 ``euler`` 换算得到的四元数列表，标量分量在首位。
        """
        phi, theta, psi = self.euler
        cp, sp = np.cos(phi * 0.5), np.sin(phi * 0.5)
        ct, st = np.cos(theta * 0.5), np.sin(theta * 0.5)
        cy, sy = np.cos(psi * 0.5), np.sin(psi * 0.5)
        return [
            float(cp * ct * cy + sp * st * sy),
            float(sp * ct * cy - cp * st * sy),
            float(cp * st * cy + sp * ct * sy),
            float(cp * ct * sy - sp * st * cy),
        ]


_ROOT = F16Paths()
_INITIAL = F16InitialCondition()


def _state[T](
    model: RuntimeInstance[T],
    initial: F16InitialCondition,
    lef: float,
    feedback: float,
    paths: F16Paths,
) -> T:
    """写入目标实例，保留父系统其他状态的默认值。"""
    x = paths.x
    return model.x.build(
        {
            x.pos_ned: initial.pos_ned,
            x.vel_body: initial.vel_body,
            x.quat: initial.quat,
            x.omega_body: initial.omega_body,
            x.actuator_position: initial.control,
            x.lef: [lef],
            x.lef_feedback: [feedback],
            x.dryden_u: [0.0],
            x.dryden_v: [0.0, 0.0],
            x.dryden_w: [0.0, 0.0],
            x.dryden_p: [0.0],
            x.dryden_q: [0.0],
            x.dryden_r: [0.0],
        }
    )


def build_initial_state[T](
    model: RuntimeInstance[T],
    cfg: F16Config | None = None,
    *,
    initial: F16InitialCondition = _INITIAL,
    paths: F16Paths = _ROOT,
) -> T:
    """按物理初值初始化刚体、作动器、LEF 与 Dryden。

    Args:
        model: 运行实例。
        cfg: 与模型一致的配置，省略使用标称配置。
        initial: 有限 SI 主机初值，LEF 按此状态调度到稳态。
        paths: 物理实例路径，不由显示名称推测。

    Returns:
        后端原生状态；不保证整机飞行配平。

    Note:
        此入口在主机转换姿态并调度 LEF，不用于 tracing；
        可微初态直接用 model.x.build。
    """
    cfg = F16Config.default() if cfg is None else cfg
    vel = np.asarray(initial.vel_body)
    alpha = float(np.arctan2(vel[2], vel[0]))
    lef = initial_lef(
        -initial.pos_ned[2], float(np.linalg.norm(vel)), alpha, cfg.lef.atmosphere
    )
    return _state(model, initial, lef, -float(np.degrees(alpha)), paths)


def build_input[T](
    model: RuntimeInstance[T],
    command: BuildValue[T] | None = None,
    *,
    dryden_noise: BuildValue[T] | None = None,
    sensor_noise: BuildValue[T] | None = None,
    paths: F16Paths = _ROOT,
) -> T:
    """按路径打包 u/d/n，保持后端原生类型及可微语义。

    Args:
        model: 运行实例。
        command: 推力与三舵面，N/rad，省略使用标称初始控制。
        dryden_noise: 四路标准化 Dryden 激励，默认零。
        sensor_noise: 23 路标准化测量噪声，默认零。
        paths: 公开输入所在的路径根。

    Returns:
        后端原生输入；其他实例输入保留声明默认值。

    Note:
        不转 NumPy、不采样、不裁剪，可用于 JAX jit/vmap 与 CasADi SX/MX。
        调用方保证数值有限，形状由 SDK 校验，物理饱和由作动器处理。
    """
    return model.u.build(
        {
            paths.u.command: _INITIAL.control if command is None else command,
            paths.u.disturbance: (0.0,) * 4 if dryden_noise is None else dryden_noise,
            paths.u.noise: (0.0,) * 23 if sensor_noise is None else sensor_noise,
        }
    )


def build_ground_initial_state[T](
    model: RuntimeInstance[T],
    cfg: F16Config,
    *,
    forward_speed_mps: float = 0.0,
    altitude_agl_m: float = 0.0,
    sink_rate_mps: float = 0.0,
    initial: F16InitialCondition = _INITIAL,
    paths: F16Paths = _ROOT,
) -> T:
    """按跑道静态预压姿态构造地面滑跑或接地初值。

    Args:
        model: 运行实例。
        cfg: 与模型一致的起落架与质量配置。
        forward_speed_mps: NED 正北水平速度，m/s，有限非负。
        altitude_agl_m: 在静态预压姿态上向上偏移的距离，m，有限非负。
        sink_rate_mps: NED Down 下降速度，m/s，有限非负。
        initial: 提供实际作动器初态，位置、姿态和速度由跑道条件覆盖。
        paths: 物理实例路径。

    Returns:
        后端原生状态；LEF 延用参考模型的零迎角地面初始化。

    Raises:
        ValueError: 速度、下降率或离地偏移非有限或为负。
    """
    for name, value in (
        ("forward_speed_mps", forward_speed_mps),
        ("altitude_agl_m", altitude_agl_m),
        ("sink_rate_mps", sink_rate_mps),
    ):
        if not np.isfinite(value) or value < 0:
            raise ValueError(f"{name} must be finite and nonnegative")
    down, roll, pitch = solve_static_ground_pose(cfg.ground, cfg.mass.mass * 9.80665)
    down -= altitude_agl_m
    cr, sr = np.cos(roll), np.sin(roll)
    cp, sp = np.cos(pitch), np.sin(pitch)
    dcm = np.array([[cp, sr * sp, cr * sp], [0.0, cr, -sr], [-sp, sr * cp, cr * cp]])
    velocity = dcm.T @ np.array([forward_speed_mps, 0.0, sink_rate_mps])
    pose = F16InitialCondition(
        pos_ned=(0.0, 0.0, down),
        vel_body=tuple(velocity),
        euler=(roll, pitch, 0.0),
        control=initial.control,
    )
    lef = initial_lef(-down, forward_speed_mps, 0.0, cfg.lef.atmosphere)
    return _state(model, pose, lef, 0.0, paths)


@dataclass(frozen=True)
class Observation:
    """23 路物理反馈的不可变主机视图。

    Attributes:
        position_ned: NED 位置，m。
        velocity_ned: NED 地速，m/s。
        euler: roll/pitch/yaw，rad。
        rates_body: FRD 角速度，rad/s。
        specific_force_body: 排除重力的 FRD 比力，m/s²。
        alpha: 气动限幅后的迎角，rad。
        beta: 气动限幅后的侧滑角，rad。
        tas: 真空速，m/s。
        qbar: 动压，Pa。
        control_actual: 实际作动器状态，N/rad/rad/rad。
    """

    position_ned: tuple[float, float, float]
    velocity_ned: tuple[float, float, float]
    euler: tuple[float, float, float]
    rates_body: tuple[float, float, float]
    specific_force_body: tuple[float, float, float]
    alpha: float
    beta: float
    tas: float
    qbar: float
    control_actual: tuple[float, float, float, float]


def read_observation[T](
    model: RuntimeInstance[T], y: T, *, clean: bool = False, paths: F16Paths = _ROOT
) -> Observation:
    """在显式主机边界读取物理反馈。

    Args:
        model: 运行实例。
        y: 完整反馈向量。
        clean: 读取无噪声向量，默认读取测量。
        paths: 公开反馈所在路径。

    Returns:
        具有 SI 单位的主机物理观测。
    """
    values = model.to_numpy(
        model.y.read(y, by="path")[paths.y.clean if clean else paths.y.measurement]
    ).reshape(-1)
    return Observation(
        (float(values[0]), float(values[1]), float(values[2])),
        (float(values[3]), float(values[4]), float(values[5])),
        (float(values[6]), float(values[7]), float(values[8])),
        (float(values[9]), float(values[10]), float(values[11])),
        (float(values[12]), float(values[13]), float(values[14])),
        float(values[15]),
        float(values[16]),
        float(values[17]),
        float(values[18]),
        (float(values[19]), float(values[20]), float(values[21]), float(values[22])),
    )
