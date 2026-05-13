"""FlyRuler Quadcopter Model.

A port of the Rust ``quad`` quadcopter simulator to the FlyRuler framework,
using the existing :class:`RigidBody6DOF` block and a custom
:class:`QuadRotorMotor` block for motor dynamics + aerodynamics.
"""

from fr_quad.blocks import QuadRotorConfig, QuadRotorMotor
from fr_quad.config import load_config
from fr_quad.system import build_initial_state, build_quad_system

__all__ = [
    "QuadRotorConfig",
    "QuadRotorMotor",
    "build_quad_system",
    "build_initial_state",
    "load_config",
]
