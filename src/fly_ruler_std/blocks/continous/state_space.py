from __future__ import annotations

import fly_ruler_core as fr
from pydantic import BaseModel, Field


def _zeros(rows: int, cols: int) -> list[list[float]]:
    return [[0.0 for _ in range(cols)] for _ in range(rows)]


def _rect_identity(rows: int, cols: int) -> list[list[float]]:
    return [[1.0 if row == col else 0.0 for col in range(cols)] for row in range(rows)]


class StateSpaceConfig(BaseModel):
    xdim: int = Field(1, gt=0, description="Dimension of state vector")
    udim: int = Field(1, gt=0, description="Dimension of input vector")
    ydim: int = Field(1, gt=0, description="Dimension of output vector")


_DEFAULT_STATE_SPACE_CONFIG = StateSpaceConfig()


@fr.block
def StateSpace(cfg: StateSpaceConfig = _DEFAULT_STATE_SPACE_CONFIG):
    """Linear continuous state-space model."""

    x = fr.state("x", (cfg.xdim,), description="System state")
    u = fr.input("u", (cfg.udim,), description="Control input")

    A = fr.param(
        "A",
        (cfg.xdim, cfg.xdim),
        default=_zeros(cfg.xdim, cfg.xdim),
        description="State matrix",
    )
    B = fr.param(
        "B",
        (cfg.xdim, cfg.udim),
        default=_zeros(cfg.xdim, cfg.udim),
        description="Input matrix",
    )
    C = fr.param(
        "C",
        (cfg.ydim, cfg.xdim),
        default=_rect_identity(cfg.ydim, cfg.xdim),
        description="Output matrix",
    )
    D = fr.param(
        "D",
        (cfg.ydim, cfg.udim),
        default=_zeros(cfg.ydim, cfg.udim),
        description="Feedthrough matrix",
    )

    y = C @ x + D @ u
    dx = A @ x + B @ u

    return fr.io(
        y=fr.output(y, dim=(cfg.ydim,), description="System output"),
        dynamics=fr.dynamics({x: dx}),
    )
