"""同步步骤循环与异步软实时任务的排序、依赖和统计合同。

运行：在仓库根目录执行 ``python packages/fly_ruler/examples/std/loops.py
[--output 目录]``；本例固定用 CasADi 编译，需要安装 CasADi。
预期：同步循环把乱序任务列表重排成 input→dynamics→record，跑 5 步后逐任务
打印 LoopStats；异步循环用 asyncio 跑 3 步并打印 ctx 与统计；最后打印枚举取值。
两个循环都不改变模型方程，只用 position_dot = rate 展示任务如何驱动同一步状态。
"""

from __future__ import annotations

import argparse
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import cast

import numpy as np
from fly_ruler_core import ModelSettings, OperationContext, runtime, targets
from fly_ruler_core import api as fr
from fly_ruler_core import compiler as compilation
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


# #region 02-loops-1
@fr.block
def IntegratorPlant() -> None:
    """为循环任务提供一个位置状态和速率输入。"""
    # 状态方程 position_dot = rate；输入单位 m/s，状态单位 m。
    rate = fr.input("rate", (1,), unit="m/s")
    position = fr.state("position", (1,), unit="m")
    fr.output("position_out", position, unit="m")
    fr.dynamics({position: rate})


@fr.system
def IntegratorSystem() -> None:
    """创建供 SyncLoop 逐步推进的公开模型。"""
    # 系统根路径为 Root，编译后的输入路径是 Root::rate。
    rate = fr.input("rate", (1,), unit="m/s")
    plant = IntegratorPlant("plant")
    rate >> plant.rate
    fr.export(position=plant.position_out)


# #endregion 02-loops-1


def show_stats(label: str, stats: LoopStats) -> None:
    """逐字段打印 LoopStats，便于对照每种溢出策略的计数含义。"""
    print(
        f"{label}: runs={stats.runs}; skipped={stats.skipped}; "
        f"cancelled={stats.cancelled}; queued_latest={stats.queued_latest}; "
        f"overlaps={stats.overlaps}; missed_deadlines={stats.missed_deadlines}; "
        f"last_runtime_s={stats.last_runtime_s}; max_runtime_s={stats.max_runtime_s}; "
        f"max_lag_s={stats.max_lag_s}; last_started_time={stats.last_started_time}; "
        f"last_finished_time={stats.last_finished_time}"
    )


def run(output: Path) -> None:
    """搭建同步与异步两条循环，打印排序结果、上下文快照与统计合同。"""

    # 固定用 CasADi 后端与 0.01 s 步长；cache_policy="reuse" 复用已有编译缓存。
    model_program = compilation.prepare(
        IntegratorSystem.build("Root"),
        settings=ModelSettings(integrator="euler", dt=0.01),
        context=OperationContext(store=output / "cache"),
    )
    model_target = compilation.compile(
        model_program,
        target=targets.casadi,
        context=OperationContext(store=output / "cache"),
    )
    model = runtime.bind(model_target)
    # #region 02-loops-2
    # state 按约定键名存放模型变量：x 连续状态、xd 离散状态、u 输入、p 参数。
    sync_context = SimulationContext(dt=model.dt)
    sync_context.state["x"] = model.x.build({"Root.plant::position": [0.0]})
    sync_context.state["xd"] = model.xd.build()
    sync_context.state["u"] = model.u.build({"Root::rate": [0.0]})
    sync_context.state["p"] = model.p.default()

    # command 任务每周期重写输入：速率从 1.0 起按 0.1 线性增加。
    def set_command(ctx: SimulationContext) -> None:
        ctx.state["u"] = model.u.build({"Root::rate": [1.0 + 0.1 * ctx.step]})
        ctx.data["command_step"] = ctx.step

    # LoopTask 用 stage/order 决定排序，wait_for 声明额外依赖。
    # BLOCKING 模式同步执行，overrun=BLOCK 表示上一次未完成时等待而非跳过。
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
    # 该辅助函数把编译模型包装成离散任务：读出 x/xd/u/p，调用 discrete_fn，
    # 再把新的 x/xd 与输出 y/effects 写回 ctx.state。
    # wait_for=("command",) 保证先刷新输入再积分。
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
    # #endregion 02-loops-2

    # 记录任务把本步输出搬到 data，并按 50 Hz 运行；order=1 使其排在 integrate 之后。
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
    # #region 02-loops-3
    # 传入顺序故意打乱：SyncLoop 按默认阶段序 input→control→dynamics→sensor→io→record
    # 与同阶段 order 重排为 command→integrate→capture。
    loop = SyncLoop(sync_context, [capture_task, model_task, command_task])
    print(
        f"sync order={[task.name for task in loop.tasks]}; tasks={loop.tasks}; "
        f"loop context matches={loop.ctx is sync_context}; stats={loop.stats}"
    )
    # 每个任务的静态合同字段都打印出来，供和 stage 排序规则对照。
    for task in loop.tasks:
        print(
            f"task {task.name}: fn={task.fn}; rate={task.rate_hz}; "
            f"stage={task.stage}; order={task.order}; wait_for={task.wait_for}; "
            f"mode={task.mode}; overrun={task.overrun}; enabled={task.enabled}"
        )
    # max_steps=5 表示推进 5 个仿真步，返回 {任务名: LoopStats}。
    sync_stats = loop.run(max_steps=5)
    # #endregion 02-loops-3
    # 循环结束后上下文保留最终时刻、状态快照、data 与停止原因。
    print(
        f"sync ctx: dt={sync_context.dt}; step={sync_context.step}; "
        f"time={sync_context.time}; wall_time={sync_context.wall_time}; "
        f"running={sync_context.running}; state={sync_context.state}; "
        f"data={sync_context.data}; stop_reason={sync_context.stop_reason}"
    )
    # 逐任务打印统计；BLOCK 策略下 missed_deadlines 记录本步超出周期的次数。
    for name, stats in sync_stats.items():
        show_stats(f"sync {name}", stats)

    # run_sync 是同步侧的一次性入口：新建上下文跑 2 步，演示不手写 SyncLoop 的用法。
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
    # request_stop 只置 running=False 并记录原因，供上层查询。
    helper_context.request_stop("demonstrated request_stop")

    # 异步循环用 0.005 s 步长，任务体是协程，用 await 让出事件循环模拟 IO。
    async_context = SimulationContext(dt=0.005)

    async def update_context(ctx: SimulationContext) -> None:
        await asyncio.sleep(0)
        ctx.state["updates"] = cast(int, ctx.state.get("updates", 0)) + 1
        ctx.data["last_wall_time"] = ctx.wall_time

    # 200 Hz、stage="io" 的单个异步任务；仍用 BLOCKING 模式提交给事件循环调度。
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
    # #region 02-loops-4
    # AsyncRealtimeLoop 接管 asyncio 事件循环，按同一套 stage/order 调度协程任务。
    async_loop = AsyncRealtimeLoop(async_context, [async_task])
    # asyncio.run 启动事件循环并等待 3 步结束。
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
    # 手动记录异步循环的停止原因。
    async_context.request_stop("async loop complete")
    # #endregion 02-loops-4

    # run_async_realtime 是异步侧的一次性入口，等价于上面的手写 AsyncRealtimeLoop。
    helper_async_context = SimulationContext(dt=0.005)

    async def count_tick(ctx: SimulationContext) -> None:
        # 累加计数后让出事件循环，避免协程长时间独占。
        ctx.data["ticks"] = cast(int, ctx.data.get("ticks", 0)) + 1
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

    # 最后打印枚举取值与编译后端，方便对照上面打印出的 mode/overrun 名字。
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
    # 只保留一个可选的缓存输出目录；省略时用临时目录并在退出时清理。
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
