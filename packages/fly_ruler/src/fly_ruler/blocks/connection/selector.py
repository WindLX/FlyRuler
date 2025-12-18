from typing import Type, Any

from pydantic import Field

from fly_ruler.core import MathBackend, Mou, Block, BlockDefinition, BlockConfig
from ..registry import register


class _SelectorConfig(BlockConfig):
    input_size: int = Field(1, gt=0, description="Size of the input signal")
    output_size: int = Field(1, gt=0, description="Size of the output signal")
    select_indices: list[int] = Field(
        [0], description="Indices of the input to select for output"
    )


@register(category="Connections")
class Selector(Block[Mou, _SelectorConfig]):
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
        backend: Type[MathBackend[Mou]],
        name: str = "selector",
        *,
        config: _SelectorConfig,
    ):
        super().__init__(backend, name, is_direct_feedthrough=True, config=config)

    @classmethod
    def define(cls, config: _SelectorConfig) -> BlockDefinition:
        bd = (
            BlockDefinition()
            .declare_input("in", shape=(config.input_size,), desc="Input signal")
            .declare_output(
                "out", shape=(config.output_size,), desc="Selected output signal"
            )
        )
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
        output_signal = self.backend.get_at(input_signal, self.config.select_indices)
        return {"out": output_signal}
