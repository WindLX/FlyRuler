"""__MODEL_TITLE__：物理组件、声明与模型使用接口。"""

from .components import Propulsion, PropulsionConfig
from .config import AircraftConfig, BodyConfig
from .init import Observation, build_input, init, read_observation
from .layout import AircraftPaths
from .system import AircraftSystem

__all__ = [
    "AircraftConfig",
    "BodyConfig",
    "AircraftSystem",
    "AircraftPaths",
    "Propulsion",
    "PropulsionConfig",
    "init",
    "build_input",
    "Observation",
    "read_observation",
]
