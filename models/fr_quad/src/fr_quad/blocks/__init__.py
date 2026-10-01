"""Reusable physical and observation blocks exported by :mod:`fr_quad`.

Configuration classes are re-exported here for compatibility with existing
model-building code; their definitions and unit conventions live in
:mod:`fr_quad.config`.
"""

from fly_ruler_std.blocks.physics import GroundContact

from fr_quad.config import (
    GroundContactConfig,
    GroundContactPointConfig,
    QuadRotorConfig,
    SensorNoiseConfig,
    UncertaintyConfig,
)

from .mass import MassProperties
from .rotor import QuadRotorAerodynamics, QuadRotorMotor
from .sensor import QuadSensor
from .wind import ExternalWind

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
    "SensorNoiseConfig",
    "UncertaintyConfig",
]
