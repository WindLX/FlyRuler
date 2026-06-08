"""FlyRuler Quadcopter Model.

A port of the Rust ``quad`` quadcopter simulator to the FlyRuler framework,
using the existing :class:`RigidBody6DOF` block and custom quadrotor motor
and aerodynamic force/moment blocks.
"""

from fr_quad.blocks import QuadRotorAerodynamics, QuadRotorConfig, QuadRotorMotor
from fr_quad.config import load_config
from fr_quad.system import QuadSystem, build_initial_state

__all__ = [
    "QuadRotorAerodynamics",
    "QuadRotorConfig",
    "QuadRotorMotor",
    "QuadSystem",
    "build_initial_state",
    "load_config",
]
