from typing import Type

import numpy as np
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


def _zeros(shape: tuple[int, ...]) -> list[float] | list[list[float]]:
    if len(shape) == 1:
        return [0.0] * shape[0]
    rows, cols = shape
    return [[0.0 for _ in range(cols)] for _ in range(rows)]


class _DelayConfig(BlockConfig):
    steps: int = Field(1, gt=0, description="Number of delay steps")
    shape: tuple[int,] | tuple[int, int] = Field(
        (1,), description="Shape of the input signal"
    )


@register(category="Discrete Systems")
class Delay(Block[_DelayConfig, Symbol]):
    """
    离散延迟模块 (z^-N).

    Output:
        y[k] = u[k - steps]

    Implementation:
        使用移位寄存器 (Shift Register) 方式实现。
        State 'buffer' shape: (steps, signal_dim)
    """

    Config: Type = _DelayConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "delay",
        *,
        parent: System,
        config: _DelayConfig,
    ):
        super().__init__(backend, name, config=config, parent=parent)

        self.flatten_shape = (1, np.prod(config.shape).item())

    @classmethod
    def define(cls, config: _DelayConfig) -> BlockDefinition:
        buffer_shape = (config.steps, np.prod(config.shape).item())

        bd = (
            BlockDefinition()
            .declare_input("u", dim=config.shape, desc="Input signal")
            .declare_output("y", dim=config.shape, desc="Output signal", source="state")
            .declare_discrete_state("buffer", dim=buffer_shape, desc="Delay buffer")
            .declare_param(
                "initial_value",
                dim=config.shape,
                desc="Initial value for delay buffer",
                default=_zeros(config.shape),
            )
        )
        return bd

    def compute_state_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup:
        # y = buffer 的最后一个元素 (最旧的数据)
        buffer = xd.buffer
        y = self.backend.reshape(buffer[-1], self.config.shape)
        return SymbolGroup(y=y)

    def compute_next_step(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup:
        backend = self.backend

        buffer = xd.buffer
        curr_u = u.u

        u_reshaped = backend.reshape(curr_u, self.flatten_shape)

        old_data = buffer[:-1]
        new_buffer = backend.concatenate([u_reshaped, old_data], axis=0)

        return SymbolGroup(buffer=new_buffer)
