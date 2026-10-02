"""同步步骤循环与异步软实时任务的排序、依赖和统计合同。"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

import fly_ruler_core as fr
import numpy as np
from fly_ruler_std.runtime.loop import (
    AsyncRealtimeLoop,
    LoopStats,
    LoopTask,
    OverrunPolicy,
    SimulationContext,
    SyncLoop,
    TaskMode,
    make_discrete_model_task,
    run_async_realtime,
    run_sync,
)


@fr.block
def IntegratorPlant() -> None:
    """为循环任务提供一个位置状态和速率输入。"""
    rate = fr.input("rate", (1,), unit="m/s")
    position = fr.state("position", (1,), unit="m")
    fr.output("position_out", position, unit="m")
    fr.dynamics({position: rate})


@fr.system
def IntegratorSystem() -> None:
    """创建供 SyncLoop 逐步推进的公开模型。"""
    rate = fr.input("rate", (1,), unit="m/s")
    plant = IntegratorPlant("plant")
    rate >> plant.rate
    fr.export(position=plant.position_out)


def show_stats(label: str, stats: LoopStats) -> None:
    print(
        f"{label}: runs={stats.runs}; skipped={stats.skipped}; "
        f"cancelled={stats.cancelled}; queued_latest={stats.queued_latest}; "
        f"overlaps={stats.overlaps}; missed_deadlines={stats.missed_deadlines}; "
        f"last_runtime_s={stats.last_runtime_s}; max_runtime_s={stats.max_runtime_s}; "
        f"max_lag_s={stats.max_lag_s}; last_started_time={stats.last_started_time}; "
        f"last_finished_time={stats.last_finished_time}"
    )


def run(output: Path) -> None:
    model = fr.Compiler(
        fr.CompilerSpec(
            integrator="euler",
            dt=0.01,
            artifact_dir=output / "cache",
            cache_policy="reuse",
        )
    ).compile(IntegratorSystem.build("Root"), target=fr.targets.casadi)
    sync_context = SimulationContext(dt=model.dt)
    sync_context.state["x"] = model.x.build({"Root.plant::position": [0.0]})
    sync_context.state["xd"] = model.xd.build()
    sync_context.state["u"] = model.u.build({"Root::rate": [0.0]})
    sync_context.state["p"] = model.p.default()

    def set_command(ctx: SimulationContext) -> None:
        ctx.state["u"] = model.u.build({"Root::rate": [1.0 + 0.1 * ctx.step]})
        ctx.data["command_step"] = ctx.step

    command_task = LoopTask(
        name="command",
        fn=set_command,
        rate_hz=100.0,
        stage="input",
        order=0,
        wait_for=(),
        mode=TaskMode.BLOCKING,
        overrun=OverrunPolicy.BLOCK,
        enabled=True,
    )
    model_task = make_discrete_model_task(
        model,
        name="integrate",
        rate_hz=100.0,
        x_key="x",
        xd_key="xd",
        u_key="u",
        p_key="p",
        y_key="y",
        effects_key="effects",
        stage="dynamics",
        order=0,
        wait_for=("command",),
    )

    def capture_state(ctx: SimulationContext) -> None:
        ctx.data["last_position"] = ctx.state["y"]
        ctx.data["recorded_step"] = ctx.step

    capture_task = LoopTask(
        name="capture",
        fn=capture_state,
        rate_hz=50.0,
        stage="record",
        order=1,
        wait_for=("integrate",),
        mode=TaskMode.BLOCKING,
        overrun=OverrunPolicy.BLOCK,
        enabled=True,
    )
    loop = SyncLoop(sync_context, [capture_task, model_task, command_task])
    print(
        f"sync order={[task.name for task in loop.tasks]}; tasks={loop.tasks}; "
        f"loop context matches={loop.ctx is sync_context}; stats={loop.stats}"
    )
    for task in loop.tasks:
        print(
            f"task {task.name}: fn={task.fn}; rate={task.rate_hz}; "
            f"stage={task.stage}; order={task.order}; wait_for={task.wait_for}; "
            f"mode={task.mode}; overrun={task.overrun}; enabled={task.enabled}"
        )
    sync_stats = loop.run(max_steps=5)
    print(
        f"sync ctx: dt={sync_context.dt}; step={sync_context.step}; "
        f"time={sync_context.time}; wall_time={sync_context.wall_time}; "
        f"running={sync_context.running}; state={sync_context.state}; "
        f"data={sync_context.data}; stop_reason={sync_context.stop_reason}"
    )
    for name, stats in sync_stats.items():
        show_stats(f"sync {name}", stats)

    helper_context = SimulationContext(dt=model.dt)
    helper_context.state["x"] = model.x.build({"Root.plant::position": [0.0]})
    helper_context.state["xd"] = model.xd.build()
    helper_context.state["u"] = model.u.build({"Root::rate": [0.5]})
    helper_context.state["p"] = model.p.default()
    helper_stats = run_sync(
        helper_context,
        [make_discrete_model_task(model, name="step", rate_hz=100.0)],
        max_steps=2,
    )
    show_stats("run_sync step", helper_stats["step"])
    helper_context.request_stop("demonstrated request_stop")

    async_context = SimulationContext(dt=0.005)

    async def update_context(ctx: SimulationContext) -> None:
        await asyncio.sleep(0)
        ctx.state["updates"] = int(ctx.state.get("updates", 0)) + 1
        ctx.data["last_wall_time"] = ctx.wall_time

    async_task = LoopTask(
        name="async-update",
        fn=update_context,
        rate_hz=200.0,
        stage="io",
        order=0,
        wait_for=(),
        mode=TaskMode.BLOCKING,
        overrun=OverrunPolicy.BLOCK,
        enabled=True,
    )
    async_loop = AsyncRealtimeLoop(async_context, [async_task])
    async_stats = asyncio.run(async_loop.run(max_steps=3))
    print(
        f"async ctx: dt={async_context.dt}; step={async_context.step}; "
        f"time={async_context.time}; wall_time={async_context.wall_time}; "
        f"running={async_context.running}; state={async_context.state}; "
        f"data={async_context.data}; stop_reason={async_context.stop_reason}; "
        f"tasks={async_loop.tasks}; loop stats={async_loop.stats}; "
        f"loop context matches={async_loop.ctx is async_context}"
    )
    for name, stats in async_stats.items():
        show_stats(f"async {name}", stats)
    async_context.request_stop("async loop complete")

    helper_async_context = SimulationContext(dt=0.005)

    async def count_tick(ctx: SimulationContext) -> None:
        ctx.data["ticks"] = int(ctx.data.get("ticks", 0)) + 1
        await asyncio.sleep(0)

    helper_async_stats = asyncio.run(
        run_async_realtime(
            helper_async_context,
            [
                LoopTask(
                    name="tick",
                    fn=count_tick,
                    rate_hz=200.0,
                    mode=TaskMode.BLOCKING,
                    overrun=OverrunPolicy.BLOCK,
                )
            ],
            max_steps=2,
        )
    )
    show_stats("run_async_realtime tick", helper_async_stats["tick"])

    print(
        "task modes="
        f"{TaskMode.BLOCKING.value}, {TaskMode.BACKGROUND.value}, "
        f"{TaskMode.DETACHED.value}; "
        "overrun policies="
        f"{OverrunPolicy.ALLOW_OVERLAP.value}, {OverrunPolicy.BLOCK.value}, "
        f"{OverrunPolicy.CANCEL_PREVIOUS.value}, {OverrunPolicy.QUEUE_LATEST.value}, "
        f"{OverrunPolicy.SKIP.value}"
    )
    print(
        f"compiled model backend={model.backend.name}; "
        f"x={np.asarray(sync_context.state['x'])}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="运行同步定步长与 asyncio 软实时任务，并检查依赖顺序和 LoopStats。"
    )
    parser.add_argument(
        "--output", type=Path, help="编译缓存目录；省略时自动清理临时目录。"
    )
    args = parser.parse_args()
    if args.output is not None:
        args.output.mkdir(parents=True, exist_ok=True)
        run(args.output)
        return
    with TemporaryDirectory(prefix="flyruler-loops-") as directory:
        run(Path(directory))


if __name__ == "__main__":
    main()
