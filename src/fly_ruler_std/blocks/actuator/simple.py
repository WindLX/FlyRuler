from __future__ import annotations

import fly_ruler_core as fr
from pydantic import BaseModel, Field

_NO_LIMIT = 1.0e12


def _filled(size: int, value: float) -> list[float]:
    return [value] * size


class SimpleActuatorConfig(BaseModel):
    adim: int = Field(1, gt=0, description="Actuator dimension")
    is_trim: bool = Field(False, description="Whether the actuator is in trimmed mode")
    expose_params: bool = Field(
        True,
        description="Declare gains and limits as runtime parameters",
    )
    gain: list[float] | None = Field(
        None, description="Actuator gain (overrides default)"
    )
    rate_limit: list[float] | None = Field(
        None, description="Actuator rate limit (overrides default)"
    )
    position_lower: list[float] | None = Field(
        None, description="Actuator position lower limit"
    )
    position_upper: list[float] | None = Field(
        None, description="Actuator position upper limit"
    )
    initial_position: list[float] | None = Field(
        None, description="Initial actuator position"
    )


_DEFAULT_SIMPLE_ACTUATOR_CONFIG = SimpleActuatorConfig()


@fr.block
def SimpleActuator(cfg: SimpleActuatorConfig = _DEFAULT_SIMPLE_ACTUATOR_CONFIG):
    """First-order actuator with optional rate and position limits."""

    m = fr.math
    command = fr.input("command", (cfg.adim,), description="Actuator command")
    position = fr.state("position", (cfg.adim,), description="Actuator position state")
    gain_default = cfg.gain if cfg.gain is not None else _filled(cfg.adim, 1.0)
    rate_limit_default = (
        cfg.rate_limit if cfg.rate_limit is not None else _filled(cfg.adim, _NO_LIMIT)
    )
    lower_default = (
        cfg.position_lower
        if cfg.position_lower is not None
        else _filled(cfg.adim, -_NO_LIMIT)
    )
    upper_default = (
        cfg.position_upper
        if cfg.position_upper is not None
        else _filled(cfg.adim, _NO_LIMIT)
    )
    initial_default = (
        cfg.initial_position
        if cfg.initial_position is not None
        else _filled(cfg.adim, 0.0)
    )

    if cfg.expose_params:
        gain = fr.param(
            "gain",
            (cfg.adim,),
            default=gain_default,
            description="Actuator gain",
        )
        rate_limit = fr.param(
            "rate_limit",
            (cfg.adim,),
            default=rate_limit_default,
            description="Actuator rate limit",
        )
        position_lower = fr.param(
            "position_lower",
            (cfg.adim,),
            default=lower_default,
            description="Actuator position lower limit",
        )
        position_upper = fr.param(
            "position_upper",
            (cfg.adim,),
            default=upper_default,
            description="Actuator position upper limit",
        )
        fr.param(
            "initial_position",
            (cfg.adim,),
            default=initial_default,
            description="Initial actuator position",
        )
    else:
        gain = m.vector(gain_default)
        rate_limit = m.vector(rate_limit_default)
        position_lower = m.vector(lower_default)
        position_upper = m.vector(upper_default)

    clipped_command = (
        command if cfg.is_trim else m.clip(command, position_lower, position_upper)
    )
    dpos = gain * (clipped_command - position)
    dpos = dpos if cfg.is_trim else m.clip(dpos, -rate_limit, rate_limit)

    fr.output(
        "position_out", position, dim=(cfg.adim,), description="Actuator position"
    )
    fr.dynamics({position: dpos})
    if not cfg.is_trim:
        fr.constrain({position: m.clip(position, position_lower, position_upper)})
