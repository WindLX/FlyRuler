"""物理初值、原生后端输入打包与主机观测读取。"""

from dataclasses import dataclass

import numpy as np
from fly_ruler_core.runtime.backend import BuildValue, NumpyArray
from fly_ruler_core.runtime.instance import RuntimeInstance
from fly_ruler_std.blocks.physics import solve_static_ground_pose

from .config import QuadRotorConfig
from .layout import N_DIM, WIND_DIM, QuadPaths

__all__ = ["build_initial_state", "build_input", "read_observation", "Observation"]


_ROOT = QuadPaths()


def _vector(value: BuildValue[NumpyArray], size: int, name: str) -> NumpyArray:
    """在显式主机边界校验物理向量。"""
    vector = np.asarray(value, dtype=np.float64)
    if vector.shape != (size,) or not np.isfinite(vector).all():
        raise ValueError(f"{name} must contain {size} finite values")
    return vector


def build_initial_state[T](
    model: RuntimeInstance[T],
    cfg: QuadRotorConfig | None = None,
    *,
    altitude_agl_m: float = 0.0,
    motor_rpm: float = 5271.2117152035735,
    position: BuildValue[NumpyArray] | None = None,
    velocity_body: BuildValue[NumpyArray] = (0.0, 0.0, 0.0),
    quaternion: BuildValue[NumpyArray] | None = None,
    rates_body: BuildValue[NumpyArray] = (0.0, 0.0, 0.0),
    paths: QuadPaths = _ROOT,
) -> T:
    """从主机物理初值构造后端原生状态，保留未指定的父系统状态默认值。

    Args:
        model: 已绑定的运行实例；返回值保持其数组类型。
        cfg: 与模型一致的配置，省略时使用标称配置。
        altitude_agl_m: 静态接触预压姿态上移的距离，m，有限非负。
        motor_rpm: 四旋翼统一初始转速，rpm，有限非负；默认是原标称近似悬停值。
        position: 可选 NED 重心位置，m；给定后不解地面姿态，且不能叠加离地距离。
        velocity_body: 初始 FRD 地速，m/s，不是空气相对速度。
        quaternion: 可选 scalar-first BODY-to-NED 单位四元数，不自动归一化。
        rates_body: 初始 FRD 角速度，rad/s。
        paths: 生产实例的路径目录，支持嵌套实例。

    Returns:
        后端原生 x；转速是初态而非命令，不自动保证悬停或电机平衡。

    Raises:
        ValueError: 初值非有限、形状错误、转速/距离为负或四元数不是单位四元数。

    Note:
        默认位置与姿态复用 std 静态地面求解；转速为零、运行时参数为标称值
        才对应地面平衡。关闭接触时默认重心位置是 (0,0,-altitude_agl_m)。
        此函数是主机初始化入口，不用于 JAX tracing；原生数组可直接用 model.x.build。
    """
    if not np.isfinite(altitude_agl_m) or altitude_agl_m < 0.0:
        raise ValueError("altitude_agl_m must be finite and nonnegative")
    if not np.isfinite(motor_rpm) or motor_rpm < 0.0:
        raise ValueError("motor_rpm must be finite and nonnegative")
    cfg = QuadRotorConfig() if cfg is None else cfg
    if position is not None:
        if altitude_agl_m != 0.0:
            raise ValueError("position and altitude_agl_m cannot both be specified")
        xyz = _vector(position, 3, "position")
        roll, pitch = 0.0, 0.0
    else:
        if cfg.ground.enabled:
            down, roll, pitch = solve_static_ground_pose(
                cfg.ground, cfg.mass.mass * 9.80665
            )
        else:
            down, roll, pitch = 0.0, 0.0, 0.0
        xyz = np.array([0.0, 0.0, down - altitude_agl_m])
    if quaternion is None:
        cr, sr = np.cos(roll / 2.0), np.sin(roll / 2.0)
        cp, sp = np.cos(pitch / 2.0), np.sin(pitch / 2.0)
        quat = np.array([cr * cp, sr * cp, cr * sp, -sr * sp])
    else:
        quat = _vector(quaternion, 4, "quaternion")
        if not np.isclose(np.linalg.norm(quat), 1.0, rtol=0.0, atol=1e-10):
            raise ValueError("quaternion must have unit norm")
    return model.x.build(
        {
            paths.x.pos_ned: xyz,
            paths.x.vel_body: _vector(velocity_body, 3, "velocity_body"),
            paths.x.quat: quat,
            paths.x.omega_body: _vector(rates_body, 3, "rates_body"),
            paths.x.motor_rpms: np.full(4, motor_rpm),
        }
    )


def build_input[T](
    model: RuntimeInstance[T],
    command: BuildValue[T],
    *,
    wind_ned: BuildValue[T] | None = None,
    sensor_noise: BuildValue[T] | None = None,
    paths: QuadPaths = _ROOT,
) -> T:
    """按路径打包命令、NED 风和标准化噪声，保持后端类型及可微语义。

    Args:
        model: 已绑定的运行实例。
        command: FR/RL/FL/RR 四路归一化指令，名义范围 [-1,1]。
        wind_ned: 三路 NED 风速，m/s，省略时零风。
        sensor_noise: 19 路标准化噪声，省略时为零。
        paths: 输入所在的实例或父系统公开路径。

    Returns:
        后端原生 u，未指定的其他实例输入保留声明默认值。

    Raises:
        KeyError: 路径不属于模型。
        ValueError: 输入形状不符合 SDK 声明。

    Note:
        不采样、不裁剪、不转 NumPy；可用于 JAX jit/vmap 和 CasADi SX/MX。
        调用方保证数值有限，物理命令映射与饱和由电机组件执行。
    """
    return model.u.build(
        {
            paths.u.command: command,
            paths.u.wind: (0.0,) * WIND_DIM if wind_ned is None else wind_ned,
            paths.u.noise: (0.0,) * N_DIM if sensor_noise is None else sensor_noise,
        }
    )


@dataclass(frozen=True)
class Observation:
    """主机物理观测；位置/速度为 NED，角度与角速率为 rad/rad/s。

    Attributes:
        position_ned: 三维位置，m。
        velocity_ned: 三维速度，m/s。
        euler: roll/pitch/yaw，rad。
        rates_body: FRD p/q/r，rad/s。
        specific_force_body: 排除重力、包含接触载荷的 FRD 比力，m/s^2。
        motor_rpms: FR/RL/FL/RR 四路 RPM。
    """

    position_ned: tuple[float, float, float]
    velocity_ned: tuple[float, float, float]
    euler: tuple[float, float, float]
    rates_body: tuple[float, float, float]
    specific_force_body: tuple[float, float, float]
    motor_rpms: tuple[float, float, float, float]


def read_observation[T](
    model: RuntimeInstance[T],
    y: T,
    *,
    clean: bool = False,
    paths: QuadPaths = _ROOT,
) -> Observation:
    """在显式主机边界读取物理反馈，不从模型状态推测测量值。

    Args:
        model: 与输出对应的运行实例。
        y: 完整输出向量。
        clean: 为真时读取无噪声 clean_y，默认读取测量 y。
        paths: 公开输出路径目录。

    Returns:
        不可变主机观测，保持物理通道单位与顺序。
    """
    path = paths.y.clean if clean else paths.y.measurement
    values = model.to_numpy(model.y.read(y, by="path")[path]).reshape(-1)
    return Observation(
        (float(values[0]), float(values[1]), float(values[2])),
        (float(values[3]), float(values[4]), float(values[5])),
        (float(values[6]), float(values[7]), float(values[8])),
        (float(values[9]), float(values[10]), float(values[11])),
        (float(values[12]), float(values[13]), float(values[14])),
        (float(values[15]), float(values[16]), float(values[17]), float(values[18])),
    )
