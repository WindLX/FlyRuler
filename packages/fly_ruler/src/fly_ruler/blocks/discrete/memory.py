from typing import Type, Any

import numpy as np
from pydantic import Field

from fly_ruler.core import MathBackend, Mou, Block, BlockDefinition, BlockConfig
from ..register import register


class _MemoryConfig(BlockConfig):
    shape: tuple[int,] | tuple[int, int] = Field(
        (1,), description="Shape of the input signal"
    )


@register(category="Discrete Systems")
class Memory(Block[Mou, _MemoryConfig]):
    """
    简单记忆单元 Block。
    将输入信号延迟一个时间步输出。

    状态变量:
        mem: 记忆值
    输入变量:
        in: 输入信号
    输出变量:
        out: 输出信号 (上一个时间步的输入)
    """

    Config: Type = _MemoryConfig

    def __init__(
        self,
        backend: Type[MathBackend[Mou]],
        name: str = "memory",
        *,
        config: _MemoryConfig,
    ):
        super().__init__(backend, name, is_direct_feedthrough=False, config=config)

    @classmethod
    def define(cls, config: _MemoryConfig) -> BlockDefinition:
        bd = (
            BlockDefinition()
            .declare_input("in", shape=config.shape, desc="Input signal")
            .declare_output("out", shape=config.shape, desc="Output signal")
            .declare_discrete_state("mem", shape=config.shape, desc="Memory value")
            .declare_param(
                "initial_value",
                shape=config.shape,
                default=np.zeros(config.shape),
                desc="Initial memory value",
            )
        )
        return bd

    def initialize(self, p: dict[str, Mou]) -> dict[str, dict[str, Any]]:
        init_mem = p["initial_value"]
        return {"xd": {"mem": init_mem}}

    def compute_next_step(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ) -> dict[str, Mou]:
        val_in = u["in"]
        return {"mem": val_in}

    def compute_outputs(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ) -> dict[str, Mou]:
        val_mem = xd["mem"]
        return {"out": val_mem}
