"""FlyRuler X 型四旋翼被控对象的公开 API。

该包把标准六自由度刚体与实测电机/螺旋桨标定表、二次偏航反扭矩、NED 风、
柔性地面接触、运行时不确定度与确定性传感器向量模型组合在一起。坐标使用
NED/FRD，四元数为 scalar-first `[w, x, y, z]`（body 相对 NED），旋翼索引
数组固定使用 `FR, RL, FL, RR` 顺序。
"""

from fr_quad.blocks import (
    ExternalWind,
    GroundContact,
    MassProperties,
    QuadRotorAerodynamics,
    QuadRotorMotor,
    QuadSensor,
)
from fr_quad.config import (
    GroundContactConfig,
    GroundContactPointConfig,
    QuadRotorConfig,
    SensorNoiseConfig,
    UncertaintyConfig,
    load_config,
)
from fr_quad.system import QuadSystem, build_initial_state

__all__ = [
    "ExternalWind",
    "GroundContact",
    "GroundContactConfig",
    "GroundContactPointConfig",
    "MassProperties",
    "QuadRotorAerodynamics",
    "QuadRotorConfig",
    "QuadRotorMotor",
    "QuadSensor",
    "QuadSystem",
    "SensorNoiseConfig",
    "UncertaintyConfig",
    "build_initial_state",
    "load_config",
]
