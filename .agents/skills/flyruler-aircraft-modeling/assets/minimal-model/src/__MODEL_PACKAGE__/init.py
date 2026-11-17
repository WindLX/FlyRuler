"""用户物理初态、命令与主机观测；不声明生产动力学。"""

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from fly_ruler_core.model import VariableInfo
from fly_ruler_core.runtime import NumpyArray, RuntimeInstance

from .layout import AircraftPaths

__all__ = ["init", "build_input", "read_observation", "Observation"]


_ROOT_PATHS = AircraftPaths()


def init[T](
    model: RuntimeInstance[T],
    *,
    position_ned_m: Sequence[float] = (0, 0, 0),
    velocity_body_mps: Sequence[float] = (0, 0, 0),
    quaternion: Sequence[float] = (1, 0, 0, 0),
    angular_rate_body_rad_s: Sequence[float] = (0, 0, 0),
    thrust_fraction: float = 0.0,
    paths: AircraftPaths = _ROOT_PATHS,
) -> tuple[T, T, T, T]:
    """构造后端原生 x/xd/u/p；有限物理输入，不隐式归一化姿态。

    Args:
        model: 当前运行模型。
        position_ned_m: 三维 NED 位置，m。
        velocity_body_mps: 三维 FRD 速度，m/s。
        quaternion: 四维单位 scalar-first BODY→NED 四元数。
        angular_rate_body_rad_s: 三维 FRD 角速率，rad/s。
        thrust_fraction: 归一化滞后状态，范围 [0,1]。
        paths: 模型实例和公开输入输出路径。
    Returns:
        初始 x/xd、零命令 u 和声明默认参数 p。
    Raises:
        ValueError: 输入形状、有限性、四元数范数或油门范围不符。
    """
    values: dict[str | VariableInfo, NumpyArray] = {}
    for path, value, size in (
        (paths.position, position_ned_m, 3),
        (paths.velocity, velocity_body_mps, 3),
        (paths.quaternion, quaternion, 4),
        (paths.angular_rate, angular_rate_body_rad_s, 3),
        (paths.thrust_fraction, [thrust_fraction], 1),
    ):
        array = np.asarray(value, dtype=np.float64)
        if array.shape != (size,) or not np.isfinite(array).all():
            raise ValueError(f"invalid initial value: {path}")
        values[path] = array
    if not np.isclose(np.linalg.norm(values[paths.quaternion]), 1.0):
        raise ValueError("quaternion must be unit length")
    if not 0 <= thrust_fraction <= 1:
        raise ValueError("thrust_fraction must be in [0,1]")
    return (
        model.x.build(values),
        model.xd.build(),
        build_input(model, 0.0, paths=paths),
        model.p.default(),
    )


def build_input[T](
    model: RuntimeInstance[T],
    throttle: float,
    *,
    paths: AircraftPaths = _ROOT_PATHS,
) -> T:
    """把有限、范围 [0,1] 的主机油门打包为后端输入。

    Args:
        model: 输入所属的运行模型。
        throttle: 归一化主机命令，不在此函数中隐式钳位。
        paths: 实例与公开输入路径。
    Returns:
        保持模型后端类型的完整输入向量。
    Raises:
        ValueError: 命令非有限或超出范围。
    """
    if not np.isfinite(throttle) or not 0 <= throttle <= 1:
        raise ValueError("throttle must be finite and in [0,1]")
    return model.u.build({paths.command: [throttle]})


@dataclass(frozen=True)
class Observation:
    """13通道主机观测：位置m、NED速度m/s、单位四元数、FRD角速率rad/s。"""

    position_ned_m: tuple[float, ...]
    velocity_ned_mps: tuple[float, ...]
    quaternion: tuple[float, ...]
    angular_rate_body_rad_s: tuple[float, ...]


def read_observation[T](
    model: RuntimeInstance[T], y: T, *, paths: AircraftPaths = _ROOT_PATHS
) -> Observation:
    """在显式主机边界解读13通道观测，不读取状态或 effects。

    Args:
        model: 输出所属的运行模型。
        y: continuous/discrete 返回的完整输出向量。
        paths: 实例与公开观测路径。
    Returns:
        具有物理单位的不可变主机观测；数组转换仅发生在此边界。
    """
    value = model.to_numpy(model.y.read(y, by="path")[paths.measurement]).reshape(-1)
    return Observation(
        tuple(float(v) for v in value[:3]),
        tuple(float(v) for v in value[3:6]),
        tuple(float(v) for v in value[6:10]),
        tuple(float(v) for v in value[10:13]),
    )
