from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, TypeAlias

from .context import SimulationContext


class TaskMode(str, Enum):
    """Execution mode for a loop task."""

    BLOCKING = "blocking"
    BACKGROUND = "background"
    DETACHED = "detached"


class OverrunPolicy(str, Enum):
    """Policy for handling task overruns."""

    BLOCK = "block"
    SKIP = "skip"
    CANCEL_PREVIOUS = "cancel_previous"
    QUEUE_LATEST = "queue_latest"
    ALLOW_OVERLAP = "allow_overlap"


TaskFn: TypeAlias = Callable[[SimulationContext], Any | Awaitable[Any]]

DEFAULT_STAGE_ORDER: tuple[str, ...] = (
    "input",
    "control",
    "dynamics",
    "sensor",
    "io",
    "record",
)


@dataclass
class LoopStats:
    """Runtime statistics for one loop task."""

    runs: int = 0
    skipped: int = 0
    cancelled: int = 0
    queued_latest: int = 0
    overlaps: int = 0
    missed_deadlines: int = 0
    last_runtime_s: float = 0.0
    max_runtime_s: float = 0.0
    max_lag_s: float = 0.0
    last_started_time: float | None = None
    last_finished_time: float | None = None

    def record_runtime(self, runtime_s: float) -> None:
        self.runs += 1
        self.last_runtime_s = runtime_s
        self.max_runtime_s = max(self.max_runtime_s, runtime_s)


@dataclass(frozen=True)
class LoopTask:
    """User-provided task scheduled by the runtime loop."""

    name: str
    fn: TaskFn
    rate_hz: float
    stage: str = "dynamics"
    order: int = 0
    wait_for: Sequence[str] = field(default_factory=tuple)
    mode: TaskMode = TaskMode.BLOCKING
    overrun: OverrunPolicy = OverrunPolicy.BLOCK
    enabled: bool = True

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
