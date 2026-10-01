from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel, Field


def _zeros(shape: tuple[int, ...]) -> list[float] | list[list[float]]:
    if len(shape) == 1:
        return [0.0] * shape[0]
    rows, cols = shape
    return [[0.0 for _ in range(cols)] for _ in range(rows)]


class DelayConfig(BaseModel):
    steps: int = Field(1, gt=0, description="Number of delay steps")
    shape: tuple[int,] | tuple[int, int] = Field(
        (1,), description="Shape of the input signal"
    )


_DEFAULT_DELAY_CONFIG = DelayConfig()


@fr.block
def Delay(cfg: DelayConfig = _DEFAULT_DELAY_CONFIG):
    """N-step discrete delay implemented as a shift register."""

    flat_dim = int(np.prod(cfg.shape).item())
    buffer_shape = (cfg.steps, flat_dim)
    flattened_input_shape = (1, flat_dim)

    u = fr.input("u", cfg.shape, description="Input signal")
    buffer = fr.dstate("buffer", buffer_shape, description="Delay buffer")
    fr.param(
        "initial_value",
        cfg.shape,
        default=_zeros(cfg.shape),
        description="Initial value for delay buffer",
    )

    y = fr.math.reshape(buffer[-1], cfg.shape)
    u_reshaped = fr.math.reshape(u, flattened_input_shape)
    next_buffer = fr.math.concatenate([u_reshaped, buffer[:-1]], axis=0)
    next_buffer = fr.math.reshape(next_buffer, buffer_shape)

    fr.output("y", y, dim=cfg.shape, description="Output signal")
    fr.next_step({buffer: next_buffer})
