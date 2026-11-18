"""四旋翼整机配置聚合与 TOML 输入；局部物理校验由各组件拥有。"""

import tomllib
from pathlib import Path

from fly_ruler_std.blocks.physics import GroundContactConfig, GroundContactPointConfig
from pydantic import BaseModel, ConfigDict, Field

from .components.mass import MassConfig
from .components.rotor import MotorConfig, RotorLoadsConfig
from .components.sensor import SensorNoiseConfig

__all__ = ["QuadRotorConfig", "load_config"]


def _default_ground_config() -> GroundContactConfig:
    """构造四旋翼使用的对称四点滑橇地面接触配置。

    Returns:
        启用接触的 `GroundContactConfig`，四个接触点相对重心前后、左右对称。
    """

    points = (
        ("front_right", [0.074, 0.093, 0.08]),
        ("rear_right", [-0.074, 0.093, 0.08]),
        ("front_left", [0.074, -0.093, 0.08]),
        ("rear_left", [-0.074, -0.093, 0.08]),
    )
    return GroundContactConfig(
        enabled=True,
        friction_velocity_scale=0.05,
        contacts=[
            GroundContactPointConfig(
                name=name,
                point_body=point,
                normal_stiffness=400.0,
                normal_damping=25.0,
                rolling_resistance_coefficient=0.8,
                lateral_friction_coefficient=0.8,
                max_normal_force=200.0,
            )
            for name, point in points
        ],
    )


class QuadRotorConfig(BaseModel):
    """组合质量、电机、载荷、接触和传感器配置。

    Attributes:
        model_config: 冻结局部结构并拒绝未知字段的 Pydantic 校验策略。
        mass: 标称质量与惯量，以及质量特性扰动上界。
        motor: 指令到 RPM 标定及一阶动态。
        aero: RPM 到载荷标定、安装几何、机体阻力与载荷扰动上界。
        ground: std 四点滑橇配置，默认启用；由 std 校验接触数据。
        sensor_noise: 19 通道标准差。随机采样由调用方负责。

    Note:
        初始姿态、转速和运行时参数不属于整机编译配置。局部结构值使用
        不可变 tuple；std ground 配置保留其既有可变契约。修改组件后需重建模型。
    """

    model_config = ConfigDict(frozen=True, extra="forbid")
    mass: MassConfig = Field(default_factory=MassConfig)
    motor: MotorConfig = Field(default_factory=MotorConfig)
    aero: RotorLoadsConfig = Field(default_factory=RotorLoadsConfig)
    ground: GroundContactConfig = Field(default_factory=_default_ground_config)
    sensor_noise: SensorNoiseConfig = Field(default_factory=SensorNoiseConfig)


def load_config(path: str | Path) -> QuadRotorConfig:
    """读取 mass/motor/aero/ground/sensor_noise 分组的 TOML 配置。

    Args:
        path: TOML 文件路径，相对调用方当前目录或绝对路径。

    Returns:
        完成局部物理校验的整机配置；省略的小节使用标称默认值。

    Raises:
        FileNotFoundError: 配置文件不存在。
        ValueError: TOML 语法、字段、标定、惯量或接触配置不合法。

    Examples:
        ```python
        from fr_quad import load_config
        cfg = load_config("models/fr_quad/config.toml")
        ```
    """
    with Path(path).open("rb") as file:
        return QuadRotorConfig.model_validate(tomllib.load(file))
