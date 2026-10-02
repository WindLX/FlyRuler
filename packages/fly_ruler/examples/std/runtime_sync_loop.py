"""Deterministic multi-rate runtime loop example."""

from __future__ import annotations

from fly_ruler_std.runtime.loop import LoopTask, SimulationContext, run_sync


def main() -> None:
    ctx = SimulationContext(dt=1.0 / 100.0)
    ctx.state["position"] = 0.0
    ctx.state["velocity"] = 1.0
    ctx.data["samples"] = []

    def plant(ctx: SimulationContext) -> None:
        ctx.state["position"] += ctx.state["velocity"] * ctx.dt

    def controller(ctx: SimulationContext) -> None:
        if ctx.time > 0.5:
            ctx.state["velocity"] = -0.5

    def record(ctx: SimulationContext) -> None:
        ctx.data["samples"].append((ctx.time, ctx.state["position"]))

    stats = run_sync(
        ctx,
        [
            LoopTask("controller", controller, rate_hz=20.0, stage="control"),
            LoopTask(
                "plant",
                plant,
                rate_hz=100.0,
                stage="dynamics",
                wait_for=["controller"],
            ),
            LoopTask("record", record, rate_hz=10.0, stage="record"),
        ],
        duration=1.0,
    )

    print(f"final time: {ctx.time:.3f}s")
    print(f"final position: {ctx.state['position']:.3f}")
    print(f"recorded samples: {len(ctx.data['samples'])}")
    print(f"plant runs: {stats['plant'].runs}")


if __name__ == "__main__":
    main()
