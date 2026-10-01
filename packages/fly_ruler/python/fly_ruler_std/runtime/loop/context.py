"""仿真循环任务间共享的上下文对象。

上下文刻意保持小而透明：模型状态放在 `state`，临时消息与诊断放在 `data`。
"""

from __future__ import annotations

import time as time_module
from dataclasses import dataclass, field
from typing import Any


@dataclass
class SimulationContext:
    """仿真循环任务间共享的可变上下文。"""

    dt: float
    """固定仿真步长，单位秒，必须为正。"""

    time: float = 0.0
    """当前仿真时间，单位秒。"""

    step: int = 0
    """已完成的仿真步数。"""

    wall_time: float = field(default_factory=time_module.monotonic)
    """最近一次推进时的墙上时钟时间，单位秒，取自 `time.monotonic`。"""

    state: dict[str, Any] = field(default_factory=dict)
    """任务间共享的模型状态，按用户约定的键存取。"""

    data: dict[str, Any] = field(default_factory=dict)
    """任务间共享的临时消息与诊断数据。"""

    running: bool = True
    """循环是否继续运行；`request_stop` 会将其置为 `False`。"""

    stop_reason: str | None = None
    """请求停止时记录的原因；未请求停止为 `None`。"""

    def __post_init__(self) -> None:
        if self.dt <= 0.0:
            msg = "SimulationContext.dt must be positive"
            raise ValueError(msg)

    def request_stop(self, reason: str | None = None) -> None:
        """请求停止循环。

        Args:
            reason: 停止原因，写入 `stop_reason`；`None` 表示不记录原因。
        """
        self.running = False
        self.stop_reason = reason

    def advance(self) -> None:
        """推进一个步长：步数加一、仿真时间增加 `dt` 并刷新 `wall_time`。"""
        self.step += 1
        self.time += self.dt
        self.wall_time = time_module.monotonic()


__all__ = [
    "SimulationContext",
]
