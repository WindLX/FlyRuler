"""N 步离散延迟 Block 及其配置。"""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
from pydantic import BaseModel, Field


def _zeros(shape: tuple[int, ...]) -> list[float] | list[list[float]]:
    if len(shape) == 1:
        return [0.0] * shape[0]
    rows, cols = shape
    return [[0.0 for _ in range(cols)] for _ in range(rows)]


class DelayConfig(BaseModel):
    """离散延迟的编译期配置。"""

    steps: int = Field(1, gt=0, description="Number of delay steps")
    """延迟步数，必须为正整数。"""
    shape: tuple[int,] | tuple[int, int] = Field(
        (1,), description="Shape of the input signal"
    )
    """输入信号形状，支持一维或二维且各维为正整数。"""


_DEFAULT_DELAY_CONFIG = DelayConfig()


@fr.block
def Delay(cfg: DelayConfig = _DEFAULT_DELAY_CONFIG):
    """构造用移位寄存器实现 N 步延迟的离散 Block。

    Args:
        cfg: 延迟配置，`steps` 为延迟步数，`shape` 为输入信号形状。

    Note:
        离散状态 `buffer` 形状为 `(steps, prod(shape))`，输入 `u` 形状
        为 `shape`。每个采样步把输入移入队首、整体后移一位，输出 `y`
        取队尾元素并恢复成 `shape`。参数 `initial_value` 提供缓冲区初值。

    Examples:
        ```python
        @fr.system
        def Sys():
            u = fr.input("u", (1,))
            delay = Delay(DelayConfig(shape=(1,), steps=2), name="delay")
            u >> delay.u
            fr.export(y=delay.y)
        ```
    """

    flat_dim = int(np.prod(cfg.shape).item())
    buffer_shape = (cfg.steps, flat_dim)
    flattened_input_shape = (1, flat_dim)

    u = fr.input("u", cfg.shape, description="Input signal")
    buffer = fr.dstate("buffer", buffer_shape, description="Delay buffer")
    fr.param(
        "initial_value",
        cfg.shape,
        default=_zeros(cfg.shape),
        description="Initial value for delay buffer",
    )

    y = fr.math.reshape(buffer[-1], cfg.shape)
    u_reshaped = fr.math.reshape(u, flattened_input_shape)
    next_buffer = fr.math.concatenate([u_reshaped, buffer[:-1]], axis=0)
    next_buffer = fr.math.reshape(next_buffer, buffer_shape)

    fr.output("y", y, dim=cfg.shape, description="Output signal")
    fr.next_step({buffer: next_buffer})


__all__ = [
    "DelayConfig",
    "Delay",
]
