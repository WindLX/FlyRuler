"""四旋翼物理模型与使用工具，采用 SI、NED/FRD 和 scalar-first BODY-to-NED 四元数。"""

from .components.mass import MassConfig, MassProperties
from .components.rotor import (
    MotorConfig,
    QuadRotorAerodynamics,
    QuadRotorMotor,
    RotorLoadsConfig,
)
from .components.sensor import QuadSensor, SensorNoiseConfig
from .components.wind import ExternalWind
from .config import QuadRotorConfig, load_config
from .init import Observation, build_initial_state, build_input, read_observation
from .layout import N_DIM, ROTOR_ORDER, U_DIM, WIND_DIM, Y_DIM, Y_INDEX, QuadPaths
from .system import QuadSystem

__all__ = [
    "MassConfig",
    "MassProperties",
    "MotorConfig",
    "QuadRotorAerodynamics",
    "QuadRotorMotor",
    "RotorLoadsConfig",
    "QuadSensor",
    "SensorNoiseConfig",
    "ExternalWind",
    "QuadRotorConfig",
    "load_config",
    "Observation",
    "build_initial_state",
    "build_input",
    "read_observation",
    "QuadPaths",
    "QuadSystem",
    "N_DIM",
    "ROTOR_ORDER",
    "U_DIM",
    "WIND_DIM",
    "Y_DIM",
    "Y_INDEX",
]
