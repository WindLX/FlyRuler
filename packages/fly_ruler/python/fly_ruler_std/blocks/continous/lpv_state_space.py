"""仅通过 rho 输入调度的连续 LPV 状态空间 Block。"""

from typing import Literal, Self

import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core.api.types import Signal
from numpy.typing import NDArray
from pydantic import BaseModel, Field, field_validator, model_validator

from .state_space import _matrix_dimensions


def _real_array(value: object) -> NDArray[np.float64]:
    """在配置边界规范化静态数组；float64 输入保留原有存储。"""
    array = np.asarray(value)
    if array.dtype.kind not in "fiu":
        raise ValueError("LPV data must contain real numerical values")
    return np.asarray(array, dtype=np.float64)


class LPVStateSpaceConfig(BaseModel, arbitrary_types_allowed=True, extra="forbid"):
    """LPV 节点数据、插值策略与端口元数据。

    Note:
        grids 和 A/B/C/D 是必填静态 NumPy 数组，float64 输入不复制为列表。
        配置用于 Python 声明，不把数组或函数展开到 TOML/JSON；保存模型使用
        artifacts.save 与 runtime.bind，从最终 IR 和资源恢复，不要求保留配置对象。
        数组按只读数据使用，配置完成后不要原地修改。
    """

    grids: tuple[NDArray[np.float64], ...] = Field(repr=False)
    """按调度坐标顺序排列的非空网格轴元组，每轴有限且严格递增。"""
    A: NDArray[np.float64] = Field(repr=False)
    """状态节点表，形状 (*grid_shape,n,n)；离散版传入已离散的 Ad。"""
    B: NDArray[np.float64] = Field(repr=False)
    """输入节点表，形状 (*grid_shape,n,m)；离散版传入已离散的 Bd。"""
    C: NDArray[np.float64] = Field(repr=False)
    """输出节点表，形状 (*grid_shape,p,n)。"""
    D: NDArray[np.float64] = Field(repr=False)
    """直馈节点表，形状 (*grid_shape,p,m)。"""
    method: Literal["linear", "cubic"] = "linear"
    """节点插值方法，linear 每轴至少两点，cubic 每轴至少四点。"""
    boundary: Literal["extrapolate", "clamp"] = "extrapolate"
    """表外延续端胞/端多项式，或裁切查询坐标。"""
    sparse: bool = False
    """删除所有节点均严格为零的位置；不按阈值或当前查询判零。"""
    state_name: str = "x"
    """状态名称，默认 x。"""
    rho_unit: str = ""
    """外部调度向量单位，分量顺序与 grids 一致。"""
    x_unit: str = ""
    """状态单位，不做自动单位换算。"""
    u_unit: str = ""
    """控制输入单位。"""
    y_unit: str = ""
    """输出单位。"""

    @field_validator("A", "B", "C", "D", mode="before")
    @classmethod
    def _arrays(cls, value: object) -> NDArray[np.float64]:
        """把配置矩阵表解析为有限实数数组，统一后续维数验证所用表示。"""
        return _real_array(value)

    @field_validator("grids", mode="before")
    @classmethod
    def _axes(cls, value: object) -> tuple[NDArray[np.float64], ...]:
        """逐轴解析网格序列为实数数组，拒绝非序列网格容器。"""
        if not isinstance(value, tuple | list):
            raise ValueError("grids must be a tuple or list of grid axes")
        return tuple(_real_array(axis) for axis in value)

    @model_validator(mode="after")
    def _validate_tables(self) -> Self:
        """校验网格长度、单调性与四个矩阵表的网格维及状态空间维数。"""
        if not self.grids:
            raise ValueError("LPVStateSpace requires at least one grid axis")
        minimum = 2 if self.method == "linear" else 4
        for axis in self.grids:
            if (
                axis.ndim != 1
                or axis.size < minimum
                or not np.all(np.isfinite(axis))
                or not np.all(np.diff(axis) > 0)
            ):
                raise ValueError(
                    f"{self.method} grids require at least {minimum} finite, "
                    "strictly increasing nodes"
                )
        _matrix_dimensions(
            (self.A, self.B, self.C, self.D), tuple(axis.size for axis in self.grids)
        )
        return self


def _lpv_matrices(
    cfg: LPVStateSpaceConfig,
    rho: Signal,
) -> tuple[Signal, Signal, Signal, Signal]:
    """为连续/离散 Block 在当前作用域声明同一套固定查表资源。"""
    queries = tuple(rho[i] for i in range(len(cfg.grids)))
    if cfg.boundary == "clamp":
        queries = tuple(
            fr.math.clip(query, float(axis[0]), float(axis[-1]))
            for query, axis in zip(queries, cfg.grids, strict=True)
        )
    a, b, c, d = (
        fr.resource.matrix_table(
            name, cfg.grids, values, method=cfg.method, sparse=cfg.sparse
        )(*queries)
        for name, values in zip(
            ("A", "B", "C", "D"), (cfg.A, cfg.B, cfg.C, cfg.D), strict=True
        )
    )
    return a, b, c, d


@fr.block(config=LPVStateSpaceConfig)
def LPVStateSpace(cfg: LPVStateSpaceConfig) -> None:
    """构造外部调度连续 LPV：dx=A(rho)x+B(rho)u，y=C(rho)x+D(rho)u。

    Args:
        cfg: 必填网格和 A/B/C/D 节点数组、插值/边界策略、sparse 与端口元数据。

    Note:
        维数从表推导；输入 u:(m,) 与 rho:(网格轴数,)，输出 y:(p,)，
        连续状态 x:(n,)（名称可配置），x_out:(n,) 输出当前状态，
        单位与 x 相同；不声明矩阵运行参数。
        所有表经 matrix_table 声明，矩阵乘法与 AD 由 core 处理。
        linear 内部节点取右胞；extrapolate 延续端胞或端多项式。
        clamp 在表外的查询导数为零，分片交界处服从所选分支。
        标准 Block 不接收调度回调，也不提供内部状态调度函数。
        rho 由用户在外部计算；x_out 是直接状态输出，可以连接到用户调度
        Block 再回接 rho，实现 rho(x_out)。不要用带直馈的 y 形成真实代数环。
        不自动离散化，ZOH 由调用者在外部处理。
    """
    n, m, p = cfg.A.shape[-1], cfg.B.shape[-1], cfg.C.shape[-2]
    x = fr.state(cfg.state_name, (n,), unit=cfg.x_unit, description="LPV system state")
    u = fr.input("u", (m,), unit=cfg.u_unit, description="Control input")
    rho = fr.input(
        "rho",
        (len(cfg.grids),),
        unit=cfg.rho_unit,
        description="External scheduling coordinates in grid-axis order",
    )
    a, b, c, d = _lpv_matrices(cfg, rho)
    fr.output(
        "x_out", x, dim=(n,), unit=cfg.x_unit, description="Current continuous state"
    )
    fr.output(
        "y", c @ x + d @ u, dim=(p,), unit=cfg.y_unit, description="LPV system output"
    )
    fr.dynamics({x: a @ x + b @ u})
