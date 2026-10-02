"""Async realtime multi-rate runtime loop example with fake I/O."""

from __future__ import annotations

import asyncio

from fly_ruler_std.runtime.loop import (
    LoopTask,
    OverrunPolicy,
    SimulationContext,
    TaskMode,
    run_async_realtime,
)


class FakeClient:
    def __init__(self) -> None:
        self.sent = 0

    async def recv_command(self) -> float:
        await asyncio.sleep(0.001)
        return 0.2

    async def send_state(self, value: float) -> None:
        await asyncio.sleep(0.001)
        self.sent += 1
        print(f"sent state: {value:.3f}")


async def main() -> None:
    client = FakeClient()
    ctx = SimulationContext(dt=1.0 / 100.0)
    ctx.state.update({"x": 0.0, "u": 0.0})

    async def input_task(ctx: SimulationContext) -> None:
        ctx.state["u"] = await client.recv_command()

    def dynamics(ctx: SimulationContext) -> None:
        ctx.state["x"] += ctx.state["u"] * ctx.dt

    async def output_task(ctx: SimulationContext) -> None:
        await client.send_state(ctx.state["x"])

    stats = await run_async_realtime(
        ctx,
        [
            LoopTask("input", input_task, rate_hz=50.0, stage="input"),
            LoopTask(
                "dynamics",
                dynamics,
                rate_hz=100.0,
                stage="dynamics",
                wait_for=["input"],
            ),
            LoopTask(
                "output",
                output_task,
                rate_hz=20.0,
                stage="io",
                wait_for=["dynamics"],
                mode=TaskMode.BACKGROUND,
                overrun=OverrunPolicy.SKIP,
            ),
        ],
        duration=0.1,
    )

    print(f"final x: {ctx.state['x']:.3f}")
    print(f"messages sent: {client.sent}")
    print(f"dynamics runs: {stats['dynamics'].runs}")


if __name__ == "__main__":
    asyncio.run(main())
