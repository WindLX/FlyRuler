"""F-16 control actuator block."""

from __future__ import annotations

from fly_ruler_std.blocks.actuator import SimpleActuator, SimpleActuatorConfig

from fr_f16.config import F16ControlLimits


def F16Actuator(limits: F16ControlLimits, name: str = "actuator"):
    """Create the four-channel SI actuator block."""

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
