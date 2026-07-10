"""__MODEL_TITLE__ FlyRuler aircraft model."""

from .blocks import Propulsion, PropulsionConfig
from .config import AircraftConfig
from .system import AircraftSystem, build_initial_state

__all__ = [
    "AircraftConfig",
    "AircraftSystem",
    "Propulsion",
    "PropulsionConfig",
    "build_initial_state",
]
