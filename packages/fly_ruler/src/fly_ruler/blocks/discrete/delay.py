from typing import Type

import numpy as np
from pydantic import Field

from fly_ruler.core import MathBackend, Mou, Block, BlockDefinition, BlockConfig
from ..registry import register


class _DelayConfig(BlockConfig):
    steps: int = Field(..., gt=0, description="Number of delay steps")
    shape: tuple[int,] | tuple[int, int] = Field(
        (1,), description="Shape of the input signal"
    )


@register(category="Discrete Systems")
class Delay(Block[Mou, _DelayConfig]):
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
        backend: Type[MathBackend[Mou]],
        name: str = "delay",
        *,
        config: _DelayConfig,
    ):
        super().__init__(backend, name, is_direct_feedthrough=False, config=config)

        self.flatten_shape = (1, np.prod(config.shape).item())

    @classmethod
    def define(cls, config: _DelayConfig) -> BlockDefinition:
        buffer_shape = (config.steps, np.prod(config.shape).item())

        bd = (
            BlockDefinition()
            .declare_input("u", shape=config.shape, desc="Input signal")
            .declare_output("y", shape=config.shape, desc="Output signal")
            .declare_discrete_state("buffer", shape=buffer_shape, desc="Delay buffer")
            .declare_param(
                "initial_value",
                shape=config.shape,
                default=np.zeros(config.shape),
                desc="Initial value for delay buffer",
            )
        )
        return bd

    def initialize(self, p: dict[str, Mou]) -> dict[str, dict[str, Mou]]:
        # 初始化缓冲区，全部填入 initial_value
        initial_value = self.backend.reshape(p["initial_value"], self.flatten_shape)
        init_buffer = self.backend.concatenate(
            [initial_value] * self.config.steps, axis=0
        )
        return {"xd": {"buffer": init_buffer}}

    def compute_outputs(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ):
        # y = buffer 的最后一个元素 (最旧的数据)
        buffer = xd["buffer"]
        y = self.backend.reshape(buffer[-1], self.config.shape)
        return {"y": y}

    def compute_next_step(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ):
        backend = self.backend

        buffer = xd["buffer"]
        curr_u = u["u"]

        u_reshaped = backend.reshape(curr_u, self.flatten_shape)

        old_data = buffer[:-1]
        new_buffer = backend.concatenate([u_reshaped, old_data], axis=0)

        return {"buffer": new_buffer}
