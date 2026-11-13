"""N 步离散延迟 Block 及其配置。"""

from __future__ import annotations

import numpy as np
from fly_ruler_core import api as fr
from pydantic import BaseModel, Field, model_validator


def _zeros(shape: tuple[int, ...]) -> list[float] | list[list[float]]:
    """为向量或矩阵状态创建逐元素零初值，不共享矩阵行列表。"""
    if len(shape) == 1:
        return [0.0] * shape[0]
    rows, cols = shape
    return [[0.0 for _ in range(cols)] for _ in range(rows)]


class DelayConfig(BaseModel):
    """离散延迟的编译期配置。"""

    steps: int = Field(default=1, gt=0, description="Number of delay steps")
    """延迟步数，必须为正整数。"""
    shape: tuple[int,] | tuple[int, int] = Field(
        default=(1,), description="Shape of the input signal"
    )
    """输入信号形状，支持一维或二维且各维为正整数。"""
    initial_value: list[float] | list[list[float]] | None = Field(
        default=None, description="Initial delayed input value matching shape"
    )
    """每个延迟步的输入形状初值；`None` 表示全零。"""

    @model_validator(mode="after")
    def _validate_initial_value_shape(self) -> "DelayConfig":
        """拒绝不能与输入形状逐维对应的初值。"""
        if self.initial_value is not None:
            actual_shape = _value_shape(self.initial_value)
            if actual_shape != self.shape:
                raise ValueError(
                    f"initial_value shape {actual_shape} must match shape {self.shape}"
                )
        return self


_DEFAULT_DELAY_CONFIG = DelayConfig()


def _value_shape(value: list[float] | list[list[float]]) -> tuple[int, ...]:
    """解析有限维矩形初值的形状；非矩形嵌套序列以初值字段错误报告。"""
    try:
        return np.asarray(value, dtype=np.float64).shape
    except ValueError as error:
        raise ValueError("initial_value must be a rectangular array") from error


@fr.block(config=DelayConfig)
def Delay(cfg: DelayConfig = _DEFAULT_DELAY_CONFIG) -> None:
    """构造用移位寄存器实现 N 步延迟的离散 Block。

    Args:
        cfg: 延迟配置，`steps` 为延迟步数，`shape` 为输入信号形状。

    Note:
        离散状态 `buffer` 形状为 `(steps, prod(shape))`，输入 `u` 形状
        为 `shape`。每个采样步把输入移入队首、整体后移一位，输出 `y`
        取队尾元素并恢复成 `shape`。`initial_value` 是每个缓冲区行的初值；
        初态按 `(steps, prod(shape))` 展开并重复该行。它是离散状态默认值，
        `model.xd.build()` 使用它，显式提供 `buffer` 时则以调用方值为准；
        它不会在运行时重置状态。

    Examples:
        ```python
        @fr.system
        def Sys():
            u = fr.input("u", (1,))
            delay = Delay("delay", DelayConfig(shape=(1,), steps=2))
            u >> delay.u
            fr.export(y=delay.y)
        ```
    """

    flat_dim = int(np.prod(cfg.shape).item())
    buffer_shape = (cfg.steps, flat_dim)
    flattened_input_shape = (1, flat_dim)

    u = fr.input("u", cfg.shape, description="Input signal")
    initial_input = (
        cfg.initial_value if cfg.initial_value is not None else _zeros(cfg.shape)
    )
    initial_row = np.asarray(initial_input, dtype=np.float64).reshape(1, flat_dim)
    initial_buffer = np.repeat(initial_row, cfg.steps, axis=0)
    buffer = fr.dstate(
        "buffer",
        buffer_shape,
        default=initial_buffer,
        description="Delay buffer",
    )

    buffer_matrix = fr.math.reshape(buffer, buffer_shape)
    y = fr.math.reshape(buffer_matrix[cfg.steps - 1], cfg.shape)
    u_reshaped = fr.math.reshape(u, flattened_input_shape)
    next_buffer = fr.math.concatenate([u_reshaped, buffer_matrix[:-1]], axis=0)
    next_buffer = fr.math.reshape(next_buffer, buffer_shape)

    fr.output("y", y, dim=cfg.shape, description="Output signal")
    fr.next_step({buffer: next_buffer})
