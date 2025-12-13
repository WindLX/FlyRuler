from __future__ import annotations

from typing import Any, Type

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
    """

    # 显式使用别名，方便序列化器引用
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
        # SystemInput 只有一个输出端口，这个端口将连接到内部子系统的输入
        return BlockDefinition().declare_output(
            "out", shape=config.shape, unit=config.unit, desc="Signal from outside"
        )

    # 这里的计算逻辑在 System 仿真中通常会被优化掉，
    # 或者作为 source 节点。为了接口完整性，我们实现它。
    def initialize(self, p: dict) -> dict:
        return {"x": {}, "xd": {}}

    def compute_outputs(self, t, x, xd, u, p):
        # 简单返回零，实际值由 System.compute 时的 inputs 参数覆盖
        return {"out": self.backend.zeros(self.config.shape)}


@register(category="System")
class SystemOutput(Block[Mou, IOConfig]):
    """
    System Output Port.
    Expose an internal signal to the outside of the system.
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
        # SystemOutput 只有一个输入端口
        return BlockDefinition().declare_input(
            "in", shape=config.shape, unit=config.unit, desc="Signal to outside"
        )

    def initialize(self, p: dict) -> dict:
        return {"x": {}, "xd": {}}

    def compute_outputs(self, t, x, xd, u, p):
        # Pass-through
        return {}
