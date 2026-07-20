"""Public API for the FlyRuler X-frame quadrotor plant.

The package combines a standard six-degree-of-freedom rigid body with measured
motor/propeller tables, quadratic yaw reaction torque, NED wind, compliant
ground contact, runtime uncertainty and a deterministic sensor-vector model.
Coordinates are NED/FRD and rotor-indexed arrays use ``FR, RL, FL, RR`` order.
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
