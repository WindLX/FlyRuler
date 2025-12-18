from typing import Type, Any

from pydantic import Field

from fly_ruler.core import MathBackend, Mou, Block, BlockDefinition, BlockConfig
from ..registry import register


class _MuxConfig(BlockConfig):
    input_sizes: list[int] = Field(
        [1], description="List of input sizes to be multiplexed"
    )


@register(category="Connections")
class Mux(Block[Mou, _MuxConfig]):
    """
    多路复用器 Block。
    将多个输入信号合并为一个输出信号。

    输入变量:
        in0, in1, ... : 多个输入信号
    输出变量:
        out: 合并后的输出信号
    """

    Config = _MuxConfig

    def __init__(
        self,
        backend: Type[MathBackend[Mou]],
        name: str = "mux",
        *,
        config: _MuxConfig,
    ):
        super().__init__(backend, name, is_direct_feedthrough=True, config=config)

    @classmethod
    def define(cls, config: _MuxConfig) -> BlockDefinition:
        bd = BlockDefinition()
        for i, size in enumerate(config.input_sizes):
            bd = bd.declare_input(f"in{i}", shape=(size,), desc=f"Input signal {i}")
        total_size = sum(config.input_sizes)
        bd = bd.declare_output("out", shape=(total_size,), desc="Muxed output signal")
        return bd

    def initialize(self, p: dict[str, Mou]) -> dict[str, dict[str, Any]]:
        return {}

    def compute_outputs(
        self,
        t: Mou,
        x: dict[str, Mou],
        xd: dict[str, Mou],
        u: dict[str, Mou],
        p: dict[str, Mou],
    ) -> dict[str, Mou]:
        inputs = [u[f"in{i}"] for i in range(len(self.config.input_sizes))]
        output = self.backend.concatenate(inputs, axis=0)
        return {"out": output}
