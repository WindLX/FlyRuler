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


class _StateSpaceConfig(BlockConfig):
    xdim: int = Field(1, gt=0, description="Dimension of state vector")
    udim: int = Field(1, gt=0, description="Dimension of input vector")
    ydim: int = Field(1, gt=0, description="Dimension of output vector")


@register(category="Continuous Systems")
class StateSpace(Block[_StateSpaceConfig, Symbol]):
    """
    状态空间模型 Block。
    支持线性和非线性系统的状态更新和输出计算。
    """

    Config: Type = _StateSpaceConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "state_space",
        *,
        parent: System,
        config: _StateSpaceConfig,
    ):
        super().__init__(backend, name, config=config, parent=parent)

    @classmethod
    def define(cls, config: _StateSpaceConfig) -> BlockDefinition:
        bd = (
            BlockDefinition()
            .declare_input("u", dim=(config.udim,), desc="Control input")
            .declare_output(
                "y", dim=(config.ydim,), desc="System output", source="input"
            )
            .declare_state("x", dim=(config.xdim,), desc="System state")
            .declare_param("A", dim=(config.xdim, config.xdim), desc="State matrix")
            .declare_param("B", dim=(config.xdim, config.udim), desc="Input matrix")
            .declare_param("C", dim=(config.ydim, config.xdim), desc="Output matrix")
            .declare_param(
                "D", dim=(config.ydim, config.udim), desc="Feedthrough matrix"
            )
        )
        return bd

    def compute_input_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup[Symbol]:
        C = p.C
        D = p.D
        val_x = x.x
        val_u = u.u
        y = C @ val_x + D @ val_u
        return SymbolGroup(y=y)

    def compute_derivatives(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup[Symbol]:
        A = p.A
        B = p.B
        val_x = x.x
        val_u = u.u
        dx = A @ val_x + B @ val_u
        return SymbolGroup(x=dx)
