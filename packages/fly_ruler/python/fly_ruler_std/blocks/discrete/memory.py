"""单步记忆元 Block 及其配置。"""

from __future__ import annotations

import fly_ruler_core as fr
from pydantic import BaseModel, Field


def _zeros(shape: tuple[int, ...]) -> list[float] | list[list[float]]:
    if len(shape) == 1:
        return [0.0] * shape[0]
    rows, cols = shape
    return [[0.0 for _ in range(cols)] for _ in range(rows)]


class MemoryConfig(BaseModel):
    """单步记忆元的编译期配置。"""

    shape: tuple[int,] | tuple[int, int] = Field(
        (1,), description="Shape of the input signal"
    )
    """输入信号形状，支持一维或二维且各维为正整数。"""


_DEFAULT_MEMORY_CONFIG = MemoryConfig()


@fr.block
def Memory(cfg: MemoryConfig = _DEFAULT_MEMORY_CONFIG):
    """构造输出上一采样步输入的单步记忆元。

    Args:
        cfg: 记忆元配置，`shape` 为输入信号形状。

    Note:
        离散状态 `mem` 与输入 `input` 同形。每个采样步把当前输入写入
        `mem`，输出 `output` 为写入前的值。参数 `initial_value` 提供
        初始记忆值。

    Examples:
        ```python
        @fr.system
        def Sys():
            u = fr.input("u", (1,))
            mem = Memory(MemoryConfig(shape=(1,)), name="mem")
            u >> mem.input
            fr.export(y=mem.output)
        ```
    """

    u = fr.input("input", cfg.shape, description="Input signal")
    mem = fr.dstate("mem", cfg.shape, description="Memory value")
    fr.param(
        "initial_value",
        cfg.shape,
        default=_zeros(cfg.shape),
        description="Initial memory value",
    )

    fr.output("output", mem, dim=cfg.shape, description="Output signal")
    fr.next_step({mem: u})


__all__ = [
    "MemoryConfig",
    "Memory",
]
