from __future__ import annotations

import fly_ruler_core as fr
from pydantic import BaseModel, Field


def _zeros(shape: tuple[int, ...]) -> list[float] | list[list[float]]:
    if len(shape) == 1:
        return [0.0] * shape[0]
    rows, cols = shape
    return [[0.0 for _ in range(cols)] for _ in range(rows)]


class MemoryConfig(BaseModel):
    shape: tuple[int,] | tuple[int, int] = Field(
        (1,), description="Shape of the input signal"
    )


_DEFAULT_MEMORY_CONFIG = MemoryConfig()


@fr.block
def Memory(cfg: MemoryConfig = _DEFAULT_MEMORY_CONFIG):
    """One-step memory element."""

    u = fr.input("input", cfg.shape, description="Input signal")
    mem = fr.dstate("mem", cfg.shape, description="Memory value")
    fr.param(
        "initial_value",
        cfg.shape,
        default=_zeros(cfg.shape),
        description="Initial memory value",
    )

    return fr.io(
        output=fr.output(mem, dim=cfg.shape, description="Output signal"),
        next_step=fr.next_step({mem: u}),
    )
