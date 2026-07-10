"""Minimal continuous propulsion Block."""

from __future__ import annotations

import fly_ruler_core as fr
from pydantic import BaseModel, Field


class PropulsionConfig(BaseModel):
    """First-order thrust response parameters in SI units."""

    max_thrust_n: float = Field(default=20.0, ge=0.0)
    time_constant_s: float = Field(default=0.1, gt=0.0)


_DEFAULT_CONFIG = PropulsionConfig()


@fr.block
def Propulsion(cfg: PropulsionConfig = _DEFAULT_CONFIG) -> None:
    """Map a normalized throttle command to a delayed BODY-frame thrust."""

    throttle = fr.input("throttle", (1,), description="Normalized throttle [0, 1]")
    thrust_fraction = fr.state("thrust_fraction", (1,), description="Actual throttle")
    command = fr.math.clip(throttle, 0.0, 1.0)
    force_body = fr.math.vector([thrust_fraction[0] * cfg.max_thrust_n, 0.0, 0.0])

    fr.output("force_body", force_body, dim=(3,), description="Propulsive force (N)")
    fr.dynamics({thrust_fraction: (command - thrust_fraction) / cfg.time_constant_s})
    fr.constrain({thrust_fraction: fr.math.clip(thrust_fraction, 0.0, 1.0)})
