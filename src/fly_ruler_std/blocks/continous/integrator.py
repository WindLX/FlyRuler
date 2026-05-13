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

_NO_LIMIT = 1.0e12


def _filled(size: int, value: float) -> list[float]:
    return [value] * size


class _IntegratorConfig(BlockConfig):
    xdim: int = Field(1, gt=0, description="Dimension of state vector")


@register(category="Continuous Systems")
class Integrator(Block[_IntegratorConfig, Symbol]):
    """
    简单的积分器 Block。
    将状态导数积分得到状态更新，支持状态变量的上下限约束。
    """

    Config: Type = _IntegratorConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "integrator",
        *,
        parent: System,
        config: _IntegratorConfig,
    ):
        super().__init__(backend, name, config=config, parent=parent)

    @classmethod
    def define(cls, config: _IntegratorConfig) -> BlockDefinition:
        bd = (
            BlockDefinition()
            .declare_input("xdot", dim=(config.xdim,), desc="State derivative")
            .declare_state("x", dim=(config.xdim,), desc="State")
            .declare_output(
                "x_out", dim=(config.xdim,), desc="State output", source="state"
            )
            .declare_param(
                "upper_limit",
                dim=(config.xdim,),
                desc="Upper limits for state variables",
                default=_filled(config.xdim, _NO_LIMIT),
            )
            .declare_param(
                "lower_limit",
                dim=(config.xdim,),
                desc="Lower limits for state variables",
                default=_filled(config.xdim, -_NO_LIMIT),
            )
        )
        return bd

    def compute_derivatives(
        self,
        t: Symbol,
        x: SymbolGroup[Symbol],
        xd: SymbolGroup[Symbol],
        u: SymbolGroup[Symbol],
        p: SymbolGroup[Symbol],
    ) -> SymbolGroup[Symbol]:
        return SymbolGroup(x=u.xdot)

    def constrain_continuous_states(
        self,
        t: Symbol,
        x: SymbolGroup[Symbol],
        xd: SymbolGroup[Symbol],
        u: SymbolGroup[Symbol],
        p: SymbolGroup[Symbol],
    ) -> SymbolGroup[Symbol]:
        backend = self.backend
        upper = p.upper_limit
        lower = p.lower_limit

        return SymbolGroup(
            x=backend.clip(x.x, lower, upper),
        )
