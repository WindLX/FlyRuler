"""F-16 control actuator block."""

from __future__ import annotations

from fly_ruler_std.blocks.actuator import SimpleActuator, SimpleActuatorConfig

from fr_f16.config import F16ControlLimits


def F16Actuator(limits: F16ControlLimits, name: str = "actuator"):
    """Create first-order thrust/elevator/aileron/rudder actuator dynamics.

    Channel order is fixed as ``[thrust_N, elevator_rad, aileron_rad,
    rudder_rad]``. Gains, rate limits and position limits come from one config,
    while std ``SimpleActuator`` owns saturation and state integration.
    """

    return SimpleActuator(
        SimpleActuatorConfig(
            adim=4,
            is_trim=False,
            gain=limits.gains,
            rate_limit=limits.rates,
            position_lower=limits.lower,
            position_upper=limits.upper,
            initial_position=[limits.thrust_cmd_limit_bottom, 0.0, 0.0, 0.0],
            expose_params=False,
        ),
        name=name,
    )
