"""单步记忆元 Block 及其配置。"""

from __future__ import annotations

from typing import Literal

import numpy as np
from fly_ruler_core import api as fr
from pydantic import BaseModel, Field, model_validator


def _zeros(shape: tuple[int, ...]) -> list[float] | list[list[float]]:
    """为向量或矩阵状态创建逐元素零初值，不共享矩阵行列表。"""
    if len(shape) == 1:
        return [0.0] * shape[0]
    rows, cols = shape
    return [[0.0 for _ in range(cols)] for _ in range(rows)]


class MemoryConfig(BaseModel):
    """单步记忆元的编译期配置。"""

    shape: tuple[int,] | tuple[int, int] = Field(
        default=(1,), description="Shape of the input signal"
    )
    """输入信号形状，支持一维或二维且各维为正整数。"""
    initial_value: list[float] | list[list[float]] | None = Field(
        default=None, description="Initial memory value matching shape"
    )
    """离散状态初值，必须与 `shape` 完全一致；`None` 表示全零。"""

    sample_at: Literal["start", "end"] = "end"
    """候选在主步步初或步末采样，默认步末；均在积分完成后提交。"""

    @model_validator(mode="after")
    def _validate_initial_value_shape(self) -> "MemoryConfig":
        """拒绝不能与信号形状逐维对应的初值。"""
        if self.initial_value is not None:
            actual_shape = _value_shape(self.initial_value)
            if actual_shape != self.shape:
                raise ValueError(
                    f"initial_value shape {actual_shape} must match shape {self.shape}"
                )
        return self


_DEFAULT_MEMORY_CONFIG = MemoryConfig()


def _value_shape(value: list[float] | list[list[float]]) -> tuple[int, ...]:
    """解析有限维矩形初值的形状；非矩形嵌套序列以初值字段错误报告。"""
    try:
        return np.asarray(value, dtype=np.float64).shape
    except ValueError as error:
        raise ValueError("initial_value must be a rectangular array") from error


@fr.block(config=MemoryConfig)
def Memory(cfg: MemoryConfig = _DEFAULT_MEMORY_CONFIG) -> None:
    """构造输出上一采样步输入的单步记忆元。

    Args:
        cfg: 记忆元配置，`shape` 为输入信号形状，`sample_at` 选择候选采样阶段。

    Note:
        离散状态 `mem` 与输入 `input` 同形。每个采样步把当前输入写入
        `mem`，输出 `output` 为写入前的值。`initial_value` 是离散状态
        `mem` 的声明默认值：`model.xd.build()` 使用它，显式提供 `mem`
        状态值时则以调用方值为准；它不会在运行时重置状态。
        默认 `sample_at="end"` 采样积分端点输入；`"start"` 采样步初输入。
        两者都在积分后提交，整个 RK 区间及返回输出始终读取旧记忆值。

    Examples:
        ```python
        @fr.system
        def Sys():
            u = fr.input("u", (1,))
            mem = Memory("mem", MemoryConfig(shape=(1,)))
            u >> mem.input
            fr.export(y=mem.output)
        ```
    """

    u = fr.input("input", cfg.shape, description="Input signal")
    initial_default = (
        cfg.initial_value if cfg.initial_value is not None else _zeros(cfg.shape)
    )
    mem = fr.dstate(
        "mem",
        cfg.shape,
        default=initial_default,
        description="Memory value",
    )

    fr.output("output", mem, dim=cfg.shape, description="Output signal")
    fr.next_step({mem: u}, sample_at=cfg.sample_at)
