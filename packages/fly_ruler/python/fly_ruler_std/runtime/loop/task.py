"""仿真循环的任务描述与统计数据结构。

循环任务由名称、回调、速率、阶段与溢出策略共同定义，`LoopStats` 记录单个任务
的运行统计。
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

from .context import SimulationContext


class TaskMode(str, Enum):
    """循环任务的执行模式。"""

    BLOCKING = "blocking"
    """阻塞执行：循环等待任务完成后再推进。"""

    BACKGROUND = "background"
    """后台执行：任务交给后台调度，按溢出策略决定等待、跳过或并发。"""

    DETACHED = "detached"
    """分离执行：同样交给后台调度路径处理。"""


class OverrunPolicy(str, Enum):
    """任务上一次运行未完成时的处理策略。"""

    BLOCK = "block"
    """阻塞等待上一次运行完成后再启动。"""

    SKIP = "skip"
    """跳过本次调度并计入跳过次数。"""

    CANCEL_PREVIOUS = "cancel_previous"
    """取消上一次仍在运行的任务再启动。"""

    QUEUE_LATEST = "queue_latest"
    """只保留最新一次待执行请求，合并中间请求。"""

    ALLOW_OVERLAP = "allow_overlap"
    """允许上一次运行继续并并发启动新实例。"""


type TaskFn = Callable[[SimulationContext], Any | Awaitable[Any]]

DEFAULT_STAGE_ORDER: tuple[str, ...] = (
    "input",
    "control",
    "dynamics",
    "sensor",
    "io",
    "record",
)
"""默认任务阶段顺序，用于在未显式给出阶段表时排序。"""


@dataclass
class LoopStats:
    """单个循环任务的运行统计。"""

    runs: int = 0
    """已完成运行的次数。"""

    skipped: int = 0
    """因 `skip` 策略被跳过的调度次数。"""

    cancelled: int = 0
    """因 `cancel_previous` 策略被取消的运行次数。"""

    queued_latest: int = 0
    """因 `queue_latest` 策略被合并为最新一次的次数。"""

    overlaps: int = 0
    """因 `allow_overlap` 策略产生的并发运行次数。"""

    missed_deadlines: int = 0
    """调度滞后超过 `dt` 的累计次数。"""

    last_runtime_s: float = 0.0
    """最近一次运行耗时，单位秒。"""

    max_runtime_s: float = 0.0
    """单次运行的最大耗时，单位秒。"""

    max_lag_s: float = 0.0
    """观察到的最大的调度滞后，单位秒。"""

    last_started_time: float | None = None
    """最近一次运行的墙上时钟开始时间，单位秒；未运行为 `None`。"""

    last_finished_time: float | None = None
    """最近一次运行的墙上时钟结束时间，单位秒；未运行为 `None`。"""

    def record_runtime(self, runtime_s: float) -> None:
        """登记一次运行耗时并更新计数与最大值。

        Args:
            runtime_s: 本次运行耗时，单位秒。
        """
        self.runs += 1
        self.last_runtime_s = runtime_s
        self.max_runtime_s = max(self.max_runtime_s, runtime_s)


@dataclass(frozen=True)
class LoopTask:
    """由运行时循环调度的用户任务。"""

    name: str
    """任务唯一名称，同一循环内不可重复。"""

    fn: TaskFn
    """任务回调，接收 `SimulationContext`，可为同步或异步函数。"""

    rate_hz: float
    """任务执行速率，单位赫兹，必须为正。"""

    stage: str = "dynamics"
    """任务所属阶段，用于阶段顺序排序，默认 `dynamics`。"""

    order: int = 0
    """同阶段内的排序键，默认 0。"""

    wait_for: Sequence[str] = field(default_factory=tuple)
    """需要先完成的任务名序列，默认空。"""

    mode: TaskMode = TaskMode.BLOCKING
    """执行模式，默认 `TaskMode.BLOCKING`。"""

    overrun: OverrunPolicy = OverrunPolicy.BLOCK
    """任务溢出策略，默认 `OverrunPolicy.BLOCK`。"""

    enabled: bool = True
    """是否参与调度，默认 `True`。"""

    def __post_init__(self) -> None:
        if not self.name:
            msg = "LoopTask.name must be non-empty"
            raise ValueError(msg)
        if self.rate_hz <= 0.0:
            msg = f"LoopTask {self.name!r} rate_hz must be positive"
            raise ValueError(msg)
        if self.mode not in {TaskMode.BLOCKING, TaskMode.BACKGROUND, TaskMode.DETACHED}:
            msg = f"invalid task mode {self.mode!r}"
            raise ValueError(msg)
        if self.overrun not in {
            OverrunPolicy.BLOCK,
            OverrunPolicy.SKIP,
            OverrunPolicy.CANCEL_PREVIOUS,
            OverrunPolicy.QUEUE_LATEST,
            OverrunPolicy.ALLOW_OVERLAP,
        }:
            msg = f"invalid overrun policy {self.overrun!r}"
            raise ValueError(msg)


__all__ = [
    "TaskMode",
    "OverrunPolicy",
    "TaskFn",
    "DEFAULT_STAGE_ORDER",
    "LoopStats",
    "LoopTask",
]
