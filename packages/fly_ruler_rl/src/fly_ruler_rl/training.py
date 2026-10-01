"""Host-side progress, timing, and metric logging for explicit training loops.

This module deliberately does not own models, checkpoints, task hooks, or experiment
status. ``ExperimentRun`` remains the sole owner of the run lifecycle; a
``TrainingSession`` only owns its metrics writer and monotonically increasing counters.
"""

from __future__ import annotations

import time
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import TracebackType
from typing import Literal, NamedTuple, Self

from fly_ruler_rl.logging import MetricScalar, MetricsLogger


class TrainingProgress(NamedTuple):
    """Snapshot-safe counters required to continue a training loop exactly."""

    update: int
    environment_steps: int
    elapsed_seconds: float


@dataclass(frozen=True)
class TrainingSchedule:
    """Host-side intervals for logging and checkpoint decisions.

    The final update is always due, even when it is not divisible by an interval. This
    prevents a short or interrupted experiment configuration from ending without its
    final metrics or snapshot.
    """

    total_updates: int
    log_every: int = 1
    checkpoint_every: int = 1

    def __post_init__(self) -> None:
        if isinstance(self.total_updates, bool) or self.total_updates < 0:
            raise ValueError("total_updates must be nonnegative")
        if (
            isinstance(self.log_every, bool)
            or isinstance(self.checkpoint_every, bool)
            or self.log_every <= 0
            or self.checkpoint_every <= 0
        ):
            raise ValueError("training intervals must be positive")

    def should_log(self, update: int) -> bool:
        """Return whether metrics are due after ``update`` completes."""

        return 0 < update <= self.total_updates and (
            update % self.log_every == 0 or update == self.total_updates
        )

    def should_checkpoint(self, update: int) -> bool:
        """Return whether a snapshot is due after ``update`` completes."""

        return 0 < update <= self.total_updates and (
            update % self.checkpoint_every == 0 or update == self.total_updates
        )


class TrainingSession:
    """Own one metrics stream and the counters for an explicit training loop.

    ``progress.elapsed_seconds`` is treated as time accumulated before this process.
    The local monotonic clock is added to it, so a restored snapshot continues the same
    wall-time counter. Experiment status is intentionally managed by ``ExperimentRun``.
    """

    def __init__(
        self,
        logs_dir: str | Path,
        schedule: TrainingSchedule,
        *,
        progress: TrainingProgress | None = None,
        use_tensorboard: bool = True,
    ):
        self.schedule = schedule
        self.progress = progress or TrainingProgress(0, 0, 0.0)
        if (
            self.progress.update < 0
            or self.progress.environment_steps < 0
            or self.progress.elapsed_seconds < 0.0
        ):
            raise ValueError("restored training progress must be nonnegative")
        if self.progress.update > schedule.total_updates:
            raise ValueError("restored progress exceeds scheduled updates")
        self._metrics = MetricsLogger(logs_dir, use_tensorboard=use_tensorboard)
        if (
            self._metrics.last_step is not None
            and self._metrics.last_step > self.progress.update
        ):
            raise ValueError("metrics extend beyond restored training progress")
        self._started_at = time.perf_counter() - self.progress.elapsed_seconds

    def elapsed_seconds(self) -> float:
        """Return accumulated wall time, including restored elapsed time."""

        return time.perf_counter() - self._started_at

    def record_update(
        self,
        update: int,
        *,
        environment_steps: int,
        stage: str,
        update_seconds: float,
        metrics: Mapping[str, MetricScalar],
    ) -> TrainingProgress:
        """Advance exactly one update and optionally append its scalar metrics.

        ``environment_steps`` is the number produced by this update, not the cumulative
        total. The returned progress is suitable for inclusion in a training snapshot.
        """

        if isinstance(update, bool) or update != self.progress.update + 1:
            raise ValueError("training updates must be recorded consecutively")
        if isinstance(environment_steps, bool) or environment_steps < 0:
            raise ValueError("environment_steps must be nonnegative")
        self.progress = TrainingProgress(
            update=update,
            environment_steps=self.progress.environment_steps + environment_steps,
            elapsed_seconds=self.elapsed_seconds(),
        )
        if self.schedule.should_log(update):
            self._metrics.log(
                update,
                metrics,
                environment_steps=self.progress.environment_steps,
                stage=stage,
                update_seconds=update_seconds,
                elapsed_seconds=self.progress.elapsed_seconds,
            )
        return self.progress

    def close(self) -> None:
        """Flush TensorBoard and derive CSV from the JSONL source of truth."""

        self._metrics.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exception_type: type[BaseException] | None,
        exception: BaseException | None,
        traceback: TracebackType | None,
    ) -> Literal[False]:
        del exception_type, exception, traceback
        self.close()
        return False
