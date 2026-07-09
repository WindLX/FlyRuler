from __future__ import annotations

from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from typing import Any, Literal, TypeAlias

from .context import SimulationContext

TaskMode: TypeAlias = Literal["blocking", "background", "detached"]
OverrunPolicy: TypeAlias = Literal[
    "block",
    "skip",
    "cancel_previous",
    "queue_latest",
    "allow_overlap",
]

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
    mode: TaskMode = "blocking"
    overrun: OverrunPolicy = "block"
    enabled: bool = True

    def __post_init__(self) -> None:
        if not self.name:
            msg = "LoopTask.name must be non-empty"
            raise ValueError(msg)
        if self.rate_hz <= 0.0:
            msg = f"LoopTask {self.name!r} rate_hz must be positive"
            raise ValueError(msg)
        if self.mode not in {"blocking", "background", "detached"}:
            msg = f"invalid task mode {self.mode!r}"
            raise ValueError(msg)
        if self.overrun not in {
            "block",
            "skip",
            "cancel_previous",
            "queue_latest",
            "allow_overlap",
        }:
            msg = f"invalid overrun policy {self.overrun!r}"
            raise ValueError(msg)
