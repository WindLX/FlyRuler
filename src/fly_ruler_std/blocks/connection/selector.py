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


class _SelectorConfig(BlockConfig):
    input_size: int = Field(1, gt=0, description="Size of the input signal")
    output_size: int = Field(1, gt=0, description="Size of the output signal")
    select_indices: list[int] = Field(
        [0], description="Indices of the input to select for output"
    )


@register(category="Connections")
class Selector(Block[_SelectorConfig, Symbol]):
    """
    选择器 Block。
    从输入信号中选择特定索引的元素作为输出信号。

    输入变量:
        in: 输入信号
    输出变量:
        out: 选择后的输出信号
    """

    Config = _SelectorConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "selector",
        *,
        parent: System,
        config: _SelectorConfig,
    ):
        super().__init__(backend, name, parent=parent, config=config)

    @classmethod
    def define(cls, config: _SelectorConfig) -> BlockDefinition:
        bd = (
            BlockDefinition()
            .declare_input("in", dim=(config.input_size,), desc="Input signal")
            .declare_output(
                "out",
                dim=(config.output_size,),
                desc="Selected output signal",
                source="input",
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
    ) -> SymbolGroup:
        input_signal = u["in"]
        output_signal = self.backend.get_at(input_signal, self.config.select_indices)
        return SymbolGroup(out=output_signal)
