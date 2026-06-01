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


def _zeros(shape: tuple[int, ...]) -> list[float] | list[list[float]]:
    if len(shape) == 1:
        return [0.0] * shape[0]
    rows, cols = shape
    return [[0.0 for _ in range(cols)] for _ in range(rows)]


class _MemoryConfig(BlockConfig):
    shape: tuple[int,] | tuple[int, int] = Field(
        (1,), description="Shape of the input signal"
    )


@register(category="Discrete Systems")
class Memory(Block[_MemoryConfig, Symbol]):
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
        backend: Type[MathBackend[Symbol]],
        name: str = "memory",
        *,
        parent: System,
        config: _MemoryConfig,
    ):
        super().__init__(backend, name, config=config, parent=parent)

    @classmethod
    def define(cls, config: _MemoryConfig) -> BlockDefinition:
        bd = (
            BlockDefinition()
            .declare_input("input", dim=config.shape, desc="Input signal")
            .declare_output(
                "output", dim=config.shape, desc="Output signal", source="state"
            )
            .declare_discrete_state("mem", dim=config.shape, desc="Memory value")
            .declare_param(
                "initial_value",
                dim=config.shape,
                desc="Initial memory value",
                default=_zeros(config.shape),
            )
        )
        return bd

    def compute_next_step(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        u: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup:
        val_in = u["input"]
        return SymbolGroup(mem=val_in)

    def compute_state_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup,
        xd: SymbolGroup,
        p: SymbolGroup,
    ) -> SymbolGroup:
        val_mem = xd.mem
        return SymbolGroup(output=val_mem)
