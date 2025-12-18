from __future__ import annotations

from typing import Type

from pydantic import Field

from fly_ruler.core import Block, BlockConfig, BlockDefinition, MathBackend, Mou
from .registry import register


class IOConfig(BlockConfig):
    """
    IO 模块的配置。
    前端用户可以配置这个端口的形状和单位。
    """

    shape: tuple[int, ...] = Field((1,), description="Port shape (e.g. (1,) or (3,))")
    unit: str = Field("", description="Physical unit")


@register(category="System")
class SystemInput(Block[Mou, IOConfig]):
    """
    System Input Port.
    Represent an external input to the entire system.
    系统输入端口。
    代表整个系统的外部输入。
    """

    Config = IOConfig

    def __init__(
        self,
        backend: Type[MathBackend[Mou]],
        name: str = "input",
        *,
        config: IOConfig,
    ):
        super().__init__(backend, name, config=config, is_direct_feedthrough=True)

    @classmethod
    def define(cls, config: IOConfig) -> BlockDefinition:
        return BlockDefinition().declare_output(
            "out", shape=config.shape, unit=config.unit, desc="Signal from outside"
        )

    def initialize(self, p: dict) -> dict:
        return {"x": {}, "xd": {}}

    def compute_outputs(self, t, x, xd, u, p):
        return {"out": self.backend.zeros(self.config.shape)}


@register(category="System")
class SystemOutput(Block[Mou, IOConfig]):
    """
    System Output Port.
    Expose an internal signal to the outside of the system.
    系统输出端口。
    将内部信号暴露给系统外部。
    """

    Config = IOConfig

    def __init__(
        self,
        backend: Type[MathBackend[Mou]],
        name: str = "output",
        *,
        config: IOConfig,
    ):
        super().__init__(backend, name, config=config, is_direct_feedthrough=True)

    @classmethod
    def define(cls, config: IOConfig) -> BlockDefinition:
        return BlockDefinition().declare_input(
            "in", shape=config.shape, unit=config.unit, desc="Signal to outside"
        )

    def initialize(self, p: dict) -> dict:
        return {"x": {}, "xd": {}}

    def compute_outputs(self, t, x, xd, u, p):
        return {}
