from typing import Type

from fly_ruler_core.core import (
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


class _DemuxConfig(BlockConfig):
    output_sizes: list[int] = Field(
        [1], description="List of output sizes after demultiplexing"
    )


@register(category="Connections")
class Demux(Block[_DemuxConfig, Symbol]):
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
        backend: Type[MathBackend[Symbol]],
        name: str = "demux",
        *,
        parent: System,
        config: _DemuxConfig,
    ):
        super().__init__(
            backend, name, is_direct_feedthrough=True, parent=parent, config=config
        )

    @classmethod
    def define(cls, config: _DemuxConfig) -> BlockDefinition:
        bd = BlockDefinition()
        total_size = sum(config.output_sizes)
        bd = bd.declare_input("in", dim=(total_size,), desc="Input signal")
        for i, size in enumerate(config.output_sizes):
            bd = bd.declare_output(f"out{i}", dim=(size,), desc=f"Output signal {i}")
        return bd

    def compute_outputs(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup:
        input_signal = u["in"]
        outputs = {}
        index = 0
        for i, size in enumerate(self.config.output_sizes):
            outputs[f"out{i}"] = self.backend.get_at(
                input_signal, slice(index, index + size)
            )
            index += size
        return SymbolGroup(**outputs)
