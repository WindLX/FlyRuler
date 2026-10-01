from __future__ import annotations

from typing import Any

from .context import SimulationContext
from .task import LoopTask


def make_discrete_model_task(
    model: Any,
    *,
    name: str = "model",
    rate_hz: float,
    x_key: str = "x",
    xd_key: str = "xd",
    u_key: str = "u",
    p_key: str = "p",
    y_key: str = "y",
    effects_key: str = "effects",
    stage: str = "dynamics",
    order: int = 0,
    wait_for: tuple[str, ...] = (),
) -> LoopTask:
    """Create a task that advances a FlyRuler compiled model by one discrete step."""

    def step_model(ctx: SimulationContext) -> None:
        x, xd, y, effects = model.discrete_fn(
            ctx.time,
            ctx.state[x_key],
            ctx.state[xd_key],
            ctx.state[u_key],
            ctx.state[p_key],
        )
        ctx.state[x_key] = x
        ctx.state[xd_key] = xd
        ctx.state[y_key] = y
        ctx.state[effects_key] = effects

    return LoopTask(
        name=name,
        fn=step_model,
        rate_hz=rate_hz,
        stage=stage,
        order=order,
        wait_for=wait_for,
    )
