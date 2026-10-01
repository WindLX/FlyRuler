from __future__ import annotations

import time as time_module
from dataclasses import dataclass, field
from typing import Any


@dataclass
class SimulationContext:
    """Shared state passed to simulation loop tasks.

    The context is deliberately small and transparent. Users can keep model
    state in ``state`` and temporary messages/diagnostics in ``data``.
    """

    dt: float
    time: float = 0.0
    step: int = 0
    wall_time: float = field(default_factory=time_module.monotonic)
    state: dict[str, Any] = field(default_factory=dict)
    data: dict[str, Any] = field(default_factory=dict)
    running: bool = True
    stop_reason: str | None = None

    def __post_init__(self) -> None:
        if self.dt <= 0.0:
            msg = "SimulationContext.dt must be positive"
            raise ValueError(msg)

    def request_stop(self, reason: str | None = None) -> None:
        self.running = False
        self.stop_reason = reason

    def advance(self) -> None:
        self.step += 1
        self.time += self.dt
        self.wall_time = time_module.monotonic()
