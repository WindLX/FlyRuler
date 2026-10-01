"""FlyRuler F-16 模型的公开接口。

该包把 HIFI 气动表、执行机构、质量与推力、风扰动和 23 通道传感器组装成
NED/FRD 的 SI 单位模型，对外只暴露配置类、系统装配函数和状态/输入构造函数。
"""

from .config import (
    F16AtmosphereModel,
    F16Config,
    F16ControlLimits,
    F16InitialCondition,
    F16PlantConstants,
    F16SensorNoiseConfig,
    F16UncertaintyConfig,
    F16WindConfig,
)
from .system import (
    F16System,
    build_ground_initial_state,
    build_initial_state,
    build_input,
)

__all__ = [
    "F16AtmosphereModel",
    "F16Config",
    "F16ControlLimits",
    "F16InitialCondition",
    "F16PlantConstants",
    "F16SensorNoiseConfig",
    "F16UncertaintyConfig",
    "F16WindConfig",
    "F16System",
    "build_ground_initial_state",
    "build_initial_state",
    "build_input",
]
