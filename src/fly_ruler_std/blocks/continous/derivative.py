"""
数值微分 Block。

通过一阶高通滤波器实现近似微分：G(s) = s / (tau*s + 1)
其中 tau 为滤波时间常数，值越小微分越精确但噪声放大越严重。
"""

from typing import Type

from fly_ruler_core import (
    Block,
    BlockConfig,
    BlockDefinition,
    MathBackend,
    Symbol,
    SymbolGroup,
    System,
)
from pydantic import Field

from ..registry import register


class _DerivativeConfig(BlockConfig):
    xdim: int = Field(1, gt=0, description="Signal dimension")
    tau: float = Field(
        1e-5, gt=0, description="Filter time constant (smaller = sharper derivative)"
    )


@register(category="Continuous Systems")
class Derivative(Block[_DerivativeConfig, Symbol]):
    """
    数值微分 Block。

    含一阶低通滤波，避免纯微分的噪声放大问题。
    传递函数：G(s) = s / (tau*s + 1)

    状态变量:
        x: 滤波器内部状态
    输入变量:
        u: 待微分的输入信号
    输出变量:
        dy: 滤波后的微分信号
    """

    Config = _DerivativeConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "derivative",
        *,
        parent: System,
        config: _DerivativeConfig,
    ):
        super().__init__(backend, name, config=config, parent=parent)

    @classmethod
    def define(cls, config: _DerivativeConfig) -> BlockDefinition:
        return (
            BlockDefinition()
            .declare_input("u", dim=(config.xdim,), desc="Input signal")
            .declare_output(
                "dy", dim=(config.xdim,), desc="Filtered derivative", source="input"
            )
            .declare_state("x", dim=(config.xdim,), desc="Filter internal state")
            .declare_param("tau", dim=(1,), desc="Time constant", default=[config.tau])
        )

    def compute_input_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup[Symbol],
        xd: SymbolGroup[Symbol],
        u: SymbolGroup[Symbol],
        p: SymbolGroup[Symbol],
    ) -> SymbolGroup[Symbol]:
        tau = p.tau
        val_u = u.u
        val_x = x.x
        dx = (val_u - val_x) / tau
        return SymbolGroup(dy=dx)

    def compute_derivatives(
        self,
        t: Symbol,
        x: SymbolGroup[Symbol],
        xd: SymbolGroup[Symbol],
        u: SymbolGroup[Symbol],
        p: SymbolGroup[Symbol],
    ) -> SymbolGroup[Symbol]:
        tau = p.tau
        val_u = u.u
        val_x = x.x
        dx = (val_u - val_x) / tau
        return SymbolGroup(x=dx)
