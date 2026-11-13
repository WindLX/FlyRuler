from __future__ import annotations

import asyncio
from typing import Any

import pytest
from fly_ruler_std.runtime.loop import (
    LoopTask,
    OverrunPolicy,
    SimulationContext,
    TaskMode,
    make_discrete_model_task,
    run_async_realtime,
    run_sync,
)


def test_sync_loop_runs_expected_steps_and_frequencies() -> None:
    ctx = SimulationContext(dt=0.25)
    calls: list[tuple[str, int]] = []

    def fast(ctx: SimulationContext) -> None:
        calls.append(("fast", ctx.step))

    def slow(ctx: SimulationContext) -> None:
        calls.append(("slow", ctx.step))

    stats = run_sync(
        ctx,
        [
            LoopTask("fast", fast, rate_hz=4.0),
            LoopTask("slow", slow, rate_hz=1.0),
        ],
        duration=1.0,
    )

    assert ctx.step == 4
    assert [step for name, step in calls if name == "fast"] == [0, 1, 2, 3]
    assert [step for name, step in calls if name == "slow"] == [0]
    assert stats["fast"].runs == 4
    assert stats["slow"].runs == 1


def test_sync_loop_stage_order_and_task_order_are_stable() -> None:
    ctx = SimulationContext(dt=0.1)
    calls: list[str] = []

    def make_task(name: str):
        def task(_ctx: SimulationContext) -> None:
            calls.append(name)

        return task

    run_sync(
        ctx,
        [
            LoopTask("record", make_task("record"), rate_hz=10.0, stage="record"),
            LoopTask("input", make_task("input"), rate_hz=10.0, stage="input"),
            LoopTask(
                "controller_b",
                make_task("controller_b"),
                rate_hz=10.0,
                stage="control",
                order=20,
            ),
            LoopTask(
                "controller_a",
                make_task("controller_a"),
                rate_hz=10.0,
                stage="control",
                order=10,
            ),
        ],
        max_steps=1,
    )

    assert calls == ["input", "controller_a", "controller_b", "record"]


def test_sync_loop_wait_for_requires_completed_dependency() -> None:
    ctx = SimulationContext(dt=0.1)

    def noop(_ctx: SimulationContext) -> None:
        return None

    with pytest.raises(RuntimeError, match="has not completed"):
        run_sync(
            ctx,
            [
                LoopTask("dependent", noop, rate_hz=10.0, wait_for=["later"]),
                LoopTask("later", noop, rate_hz=10.0),
            ],
            max_steps=1,
        )


def test_sync_loop_stop_when_and_request_stop() -> None:
    ctx = SimulationContext(dt=0.1)

    def stopper(ctx: SimulationContext) -> None:
        if ctx.step == 2:
            ctx.request_stop("done")

    run_sync(ctx, [LoopTask("stopper", stopper, rate_hz=10.0)], max_steps=10)
    assert ctx.step == 3
    assert ctx.stop_reason == "done"

    ctx2 = SimulationContext(dt=0.1)
    run_sync(
        ctx2,
        [LoopTask("noop", lambda _ctx: None, rate_hz=10.0)],
        stop_when=lambda c: c.step >= 2,
        max_steps=10,
    )
    assert ctx2.step == 2


def test_sync_loop_rejects_async_tasks() -> None:
    ctx = SimulationContext(dt=0.1)

    async def async_task(_ctx: SimulationContext) -> None:
        return None

    with pytest.raises(TypeError, match="cannot run async task"):
        run_sync(ctx, [LoopTask("async", async_task, rate_hz=10.0)], max_steps=1)


def test_make_discrete_model_task_updates_context_state() -> None:
    class FakeModel:
        def discrete_fn(
            self,
            t: float,
            x: int,
            xd: int,
            u: int,
            p: int,
        ) -> tuple[int, int, dict[str, Any], dict[str, Any]]:
            return x + u, xd + p, {"t": t}, {"ok": True}

    ctx = SimulationContext(dt=0.1)
    ctx.state.update({"x": 1, "xd": 2, "u": 3, "p": 4})
    task = make_discrete_model_task(FakeModel(), name="aircraft", rate_hz=10.0)
    run_sync(ctx, [task], max_steps=1)
    assert ctx.state["x"] == 4
    assert ctx.state["xd"] == 6
    assert ctx.state["y"] == {"t": 0.0}
    assert ctx.state["effects"] == {"ok": True}


def test_context_requires_positive_dt() -> None:
    with pytest.raises(ValueError, match="positive"):
        SimulationContext(dt=0.0)


def test_duplicate_task_names_are_rejected() -> None:
    ctx = SimulationContext(dt=0.1)
    task = LoopTask("same", lambda _ctx: None, rate_hz=10.0)
    with pytest.raises(ValueError, match="duplicate"):
        run_sync(ctx, [task, task], max_steps=1)


def test_async_realtime_runs_sync_and_async_tasks() -> None:
    async def scenario() -> None:
        ctx = SimulationContext(dt=0.001)
        calls: list[str] = []

        def sync_task(_ctx: SimulationContext) -> None:
            calls.append("sync")

        async def async_task(_ctx: SimulationContext) -> None:
            calls.append("async")

        stats = await run_async_realtime(
            ctx,
            [
                LoopTask("sync", sync_task, rate_hz=1000.0, stage="input"),
                LoopTask("async", async_task, rate_hz=1000.0, stage="record"),
            ],
            max_steps=2,
        )

        assert calls == ["sync", "async", "sync", "async"]
        assert stats["sync"].runs == 2
        assert stats["async"].runs == 2

    asyncio.run(scenario())


def test_async_background_does_not_block_unrelated_task() -> None:
    async def scenario() -> None:
        ctx = SimulationContext(dt=0.001)
        calls: list[str] = []

        async def slow(_ctx: SimulationContext) -> None:
            calls.append("slow_start")
            await asyncio.sleep(0.01)
            calls.append("slow_done")

        def fast(ctx: SimulationContext) -> None:
            calls.append(f"fast_{ctx.step}")

        await run_async_realtime(
            ctx,
            [
                LoopTask(
                    "slow",
                    slow,
                    rate_hz=1000.0,
                    stage="input",
                    mode=TaskMode.BACKGROUND,
                    overrun=OverrunPolicy.SKIP,
                ),
                LoopTask("fast", fast, rate_hz=1000.0, stage="dynamics"),
            ],
            max_steps=3,
        )

        assert "fast_1" in calls
        assert "fast_2" in calls

    asyncio.run(scenario())


def test_async_wait_for_background_dependency() -> None:
    async def scenario() -> None:
        ctx = SimulationContext(dt=0.001)
        calls: list[str] = []

        async def producer(_ctx: SimulationContext) -> None:
            await asyncio.sleep(0.001)
            calls.append("producer")

        def consumer(_ctx: SimulationContext) -> None:
            calls.append("consumer")

        await run_async_realtime(
            ctx,
            [
                LoopTask(
                    "producer",
                    producer,
                    rate_hz=1000.0,
                    stage="input",
                    mode=TaskMode.BACKGROUND,
                    overrun=OverrunPolicy.BLOCK,
                ),
                LoopTask(
                    "consumer",
                    consumer,
                    rate_hz=1000.0,
                    stage="control",
                    wait_for=["producer"],
                ),
            ],
            max_steps=1,
        )

        assert calls == ["producer", "consumer"]

    asyncio.run(scenario())


def test_async_overrun_skip_counts_skipped_runs() -> None:
    async def scenario() -> None:
        ctx = SimulationContext(dt=0.001)

        async def slow(_ctx: SimulationContext) -> None:
            await asyncio.sleep(0.01)

        stats = await run_async_realtime(
            ctx,
            [
                LoopTask(
                    "slow",
                    slow,
                    rate_hz=1000.0,
                    mode=TaskMode.BACKGROUND,
                    overrun=OverrunPolicy.SKIP,
                )
            ],
            max_steps=3,
        )

        assert stats["slow"].runs <= 1
        assert stats["slow"].skipped >= 1

    asyncio.run(scenario())


def test_async_overrun_cancel_previous_counts_cancelled_runs() -> None:
    async def scenario() -> None:
        ctx = SimulationContext(dt=0.001)

        async def slow(_ctx: SimulationContext) -> None:
            await asyncio.sleep(0.01)

        stats = await run_async_realtime(
            ctx,
            [
                LoopTask(
                    "slow",
                    slow,
                    rate_hz=1000.0,
                    mode=TaskMode.BACKGROUND,
                    overrun=OverrunPolicy.CANCEL_PREVIOUS,
                )
            ],
            max_steps=3,
        )

        assert stats["slow"].cancelled >= 1

    asyncio.run(scenario())


def test_async_overrun_queue_latest_counts_requests() -> None:
    async def scenario() -> None:
        ctx = SimulationContext(dt=0.001)

        async def slow(_ctx: SimulationContext) -> None:
            await asyncio.sleep(0.01)

        stats = await run_async_realtime(
            ctx,
            [
                LoopTask(
                    "slow",
                    slow,
                    rate_hz=1000.0,
                    mode=TaskMode.BACKGROUND,
                    overrun=OverrunPolicy.QUEUE_LATEST,
                )
            ],
            max_steps=3,
        )

        assert stats["slow"].queued_latest >= 1

    asyncio.run(scenario())


def test_task_dependency_snapshot_survives_caller_list_mutation() -> None:
    order: list[str] = []
    dependencies = ["input"]
    step = LoopTask(
        "step",
        lambda ctx: order.append("step"),
        rate_hz=10.0,
        wait_for=dependencies,
    )
    dependencies.append("unknown-after-construction")
    tasks = [
        LoopTask("input", lambda ctx: order.append("input"), rate_hz=10.0),
        step,
    ]
    run_sync(SimulationContext(dt=0.1), tasks, max_steps=1)
    assert order == ["input", "step"]
