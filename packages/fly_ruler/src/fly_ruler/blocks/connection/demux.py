from typing import Type, Any

from pydantic import Field

from fly_ruler.core import MathBackend, Mou, Block, BlockDefinition, BlockConfig
from ..registry import register


class _DemuxConfig(BlockConfig):
    output_sizes: list[int] = Field(
        [1], description="List of output sizes after demultiplexing"
    )


@register(category="Connections")
class Demux(Block[Mou, _DemuxConfig]):
    """
    多路解复用器 Block。
    将一个输入信号拆分为多个输出信号。

    输入变量:
        in: 输入信号
    输出变量:
        out0, out1, ... : 多个输出信号
    """

    Config = _DemuxConfig

    def __init__(
        self,
        backend: Type[MathBackend[Mou]],
        name: str = "demux",
        *,
        config: _DemuxConfig,
    ):
        super().__init__(backend, name, is_direct_feedthrough=True, config=config)

    @classmethod
    def define(cls, config: _DemuxConfig) -> BlockDefinition:
        bd = BlockDefinition()
        total_size = sum(config.output_sizes)
        bd = bd.declare_input("in", shape=(total_size,), desc="Input signal")
        for i, size in enumerate(config.output_sizes):
            bd = bd.declare_output(f"out{i}", shape=(size,), desc=f"Output signal {i}")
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
        input_signal = u["in"]
        outputs = {}
        index = 0
        for i, size in enumerate(self.config.output_sizes):
            outputs[f"out{i}"] = self.backend.get_at(
                input_signal, slice(index, index + size)
            )
            index += size
        return outputs
