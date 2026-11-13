"""普通连续状态空间：运行参数或配置中的固定矩阵。"""

from __future__ import annotations

from typing import Self

import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core.api.types import Signal
from numpy.typing import NDArray
from pydantic import BaseModel, Field, model_validator


def _zeros(rows: int, cols: int) -> list[list[float]]:
    """按行创建独立的矩形零矩阵，不在行之间共享可写列表。"""
    return [[0.0 for _ in range(cols)] for _ in range(rows)]


def _rect_identity(rows: int, cols: int) -> list[list[float]]:
    """创建矩形单位映射；公共对角线为一，其余元素为零。"""
    return [[1.0 if row == col else 0.0 for col in range(cols)] for row in range(rows)]


def _matrix_dimensions(
    matrices: tuple[NDArray[np.float64], ...], grid_shape: tuple[int, ...] = ()
) -> tuple[int, int, int]:
    """检查 A/B/C/D 的有限值及公共状态、输入、输出维数。"""
    for name, array in zip(("A", "B", "C", "D"), matrices, strict=True):
        if (
            array.ndim != len(grid_shape) + 2
            or array.shape[:-2] != grid_shape
            or min(array.shape[-2:]) < 1
        ):
            raise ValueError(f"{name} must have shape (*grid_shape, rows, columns)")
        if array.dtype.kind not in "fiu" or not np.all(np.isfinite(array)):
            raise ValueError(f"{name} must contain finite real numbers")
    A, B, C, D = matrices
    n, m, p = A.shape[-1], B.shape[-1], C.shape[-2]
    if (
        A.shape[-2:] != (n, n)
        or B.shape[-2:] != (n, m)
        or C.shape[-2:] != (p, n)
        or D.shape[-2:] != (p, m)
    ):
        raise ValueError("A/B/C/D state, input and output dimensions disagree")
    return n, m, p


class StateSpaceConfig(BaseModel):
    """普通 SS 配置；四个固定矩阵一起提供，或全部省略以保留运行参数。"""

    xdim: int = Field(default=1, gt=0, description="Dimension of state vector")
    """状态维数；固定矩阵用法自动推导，显式指定时必须一致。"""
    udim: int = Field(default=1, gt=0, description="Dimension of input vector")
    """输入维数；固定矩阵用法自动推导，显式指定时必须一致。"""
    ydim: int = Field(default=1, gt=0, description="Dimension of output vector")
    """输出维数；固定矩阵用法自动推导，显式指定时必须一致。"""
    A: list[list[float]] | None = None
    """固定状态矩阵 (n,n)；省略四矩阵时声明运行参数 A。"""
    B: list[list[float]] | None = None
    """固定输入矩阵 (n,m)；省略四矩阵时声明运行参数 B。"""
    C: list[list[float]] | None = None
    """固定输出矩阵 (p,n)；省略四矩阵时声明运行参数 C。"""
    D: list[list[float]] | None = None
    """固定直馈矩阵 (p,m)；省略四矩阵时声明运行参数 D。"""
    sparse: bool = False
    """仅压缩固定矩阵的严格零项；运行参数模式必须为 False。"""
    state_name: str = "x"
    """状态名称，默认保留原 x 路径。"""
    x_unit: str = ""
    """状态单位，不做自动单位换算。"""
    u_unit: str = ""
    """控制输入单位。"""
    y_unit: str = ""
    """输出单位。"""

    @model_validator(mode="after")
    def _validate_matrices(self) -> Self:
        """固定并核对 A/B/C/D 的状态、输入和输出维数；稀疏声明必须提供显式矩阵。"""
        supplied = (self.A, self.B, self.C, self.D)
        if all(value is None for value in supplied):
            if self.sparse:
                raise ValueError(
                    "sparse requires fixed A/B/C/D, not runtime parameters"
                )
            return self
        if any(value is None for value in supplied):
            raise ValueError("fixed A/B/C/D must be supplied together")
        dimensions = _matrix_dimensions(
            tuple(np.asarray(value, dtype=np.float64) for value in supplied)
        )
        for name, dimension, configured in zip(
            ("xdim", "udim", "ydim"),
            dimensions,
            (self.xdim, self.udim, self.ydim),
            strict=True,
        ):
            if name in self.model_fields_set and configured != dimension:
                raise ValueError(f"{name} conflicts with fixed matrices")
        self.xdim, self.udim, self.ydim = dimensions
        return self


_DEFAULT_STATE_SPACE_CONFIG = StateSpaceConfig()


def _state_space_matrices(
    cfg: StateSpaceConfig,
) -> tuple[Signal, Signal, Signal, Signal]:
    """在当前 Block 内声明一次固定矩阵资源或原运行参数。"""
    if cfg.A is not None:
        assert cfg.B is not None and cfg.C is not None and cfg.D is not None
        A, B, C, D = (
            fr.math.matrix(value, sparse=cfg.sparse)
            for value in (cfg.A, cfg.B, cfg.C, cfg.D)
        )
    else:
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
    return A, B, C, D


@fr.block(config=StateSpaceConfig)
def StateSpace(cfg: StateSpaceConfig = _DEFAULT_STATE_SPACE_CONFIG) -> None:
    """构造普通连续 SS：dx = A @ x + B @ u，y = C @ x + D @ u。

    Args:
        cfg: 维数、可选固定 A/B/C/D、固定矩阵的 sparse 及状态/端口元数据。

    Note:
        不传固定矩阵时，保留 A/B/C/D 的运行参数、默认值及完整路径；
        默认依次为零矩阵、零矩阵、矩形单位阵和零矩阵。
        配置提供四矩阵时，经 fr.math.matrix 声明静态资源，不占 model.p。
        固定矩阵改值需要重新构建；运行参数仍可通过 model.p.build 修改。
        x_out 输出当前连续状态，形状 (xdim,)，单位与状态相同。
        discrete_fn 返回的 x_out 是积分后的连续状态。
        本 Block 不接收 LPV 表，也不自动进行 ZOH 离散化。

    Examples:
        ```python
        @fr.system
        def Sys():
            u = fr.input("u", (1,))
            plant = StateSpace("plant", StateSpaceConfig(xdim=2, udim=1, ydim=1))
            u >> plant.u
            fr.export(y=plant.y)
        ```
    """
    x = fr.state(
        cfg.state_name, (cfg.xdim,), unit=cfg.x_unit, description="System state"
    )
    u = fr.input("u", (cfg.udim,), unit=cfg.u_unit, description="Control input")
    A, B, C, D = _state_space_matrices(cfg)
    fr.output(
        "x_out",
        x,
        dim=(cfg.xdim,),
        unit=cfg.x_unit,
        description="Current continuous state",
    )
    fr.output(
        "y",
        C @ x + D @ u,
        dim=(cfg.ydim,),
        unit=cfg.y_unit,
        description="System output",
    )
    fr.dynamics({x: A @ x + B @ u})
