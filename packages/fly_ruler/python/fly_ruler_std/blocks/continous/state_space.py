"""线性连续状态空间 Block 及其配置。"""

from __future__ import annotations

import fly_ruler_core as fr
from pydantic import BaseModel, Field


def _zeros(rows: int, cols: int) -> list[list[float]]:
    return [[0.0 for _ in range(cols)] for _ in range(rows)]


def _rect_identity(rows: int, cols: int) -> list[list[float]]:
    return [[1.0 if row == col else 0.0 for col in range(cols)] for row in range(rows)]


class StateSpaceConfig(BaseModel):
    """线性状态空间模型的编译期配置。"""

    xdim: int = Field(1, gt=0, description="Dimension of state vector")
    """状态向量维数，必须为正整数。"""
    udim: int = Field(1, gt=0, description="Dimension of input vector")
    """输入向量维数，必须为正整数。"""
    ydim: int = Field(1, gt=0, description="Dimension of output vector")
    """输出向量维数，必须为正整数。"""


_DEFAULT_STATE_SPACE_CONFIG = StateSpaceConfig()


@fr.block
def StateSpace(cfg: StateSpaceConfig = _DEFAULT_STATE_SPACE_CONFIG):
    """构造线性连续状态空间 Block。

    Args:
        cfg: 状态空间配置，给出状态、输入与输出维数。

    Note:
        方程为 `dx = A @ x + B @ u` 与 `y = C @ x + D @ u`。输入 `u`
        为控制量，状态 `x` 为系统状态，输出 `y` 为系统输出。参数 `A`、
        `B`、`C`、`D` 默认分别为零矩阵、零矩阵、矩形单位阵与零矩阵。

    Examples:
        ```python
        @fr.system
        def Sys():
            u = fr.input("u", (1,))
            plant = StateSpace(StateSpaceConfig(xdim=2, udim=1, ydim=1), name="plant")
            u >> plant.u
            fr.export(y=plant.y)
        ```
    """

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

    fr.output("y", y, dim=(cfg.ydim,), description="System output")
    fr.dynamics({x: dx})


__all__ = [
    "StateSpaceConfig",
    "StateSpace",
]
