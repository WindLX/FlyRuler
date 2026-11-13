"""定步长仿真循环：确定性同步循环与 asyncio 软实时循环。

`SyncLoop` 按排序后的任务顺序逐步推进；`AsyncRealtimeLoop` 按墙上时钟节拍尽力
对齐实时，并按各任务的溢出策略调度。`run_sync` 与 `run_async_realtime` 是两者的
快捷入口。
"""

from __future__ import annotations

import asyncio
import inspect
import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass, field

from .context import SimulationContext
from .task import _DEFAULT_STAGE_ORDER, LoopStats, LoopTask

type StopWhen = Callable[[SimulationContext], bool]


@dataclass
class _TaskRuntime:
    """单个任务的调度状态；活动协程、排队标记和统计只归本循环实例所有。"""

    task: LoopTask
    interval_steps: int
    stats: LoopStats = field(default_factory=LoopStats)
    active: asyncio.Task[None] | None = None
    active_tasks: set[asyncio.Task[None]] = field(default_factory=set)
    queued_latest: bool = False

    def due(self, step: int) -> bool:
        """仅在任务启用且步数落在其整数调度周期时触发。"""
        return self.task.enabled and step % self.interval_steps == 0


def _sort_tasks(
    tasks: Iterable[LoopTask],
    *,
    stage_order: Sequence[str] | None = None,
) -> list[LoopTask]:
    """按阶段、显式 order 与原始任务顺序稳定排列，未知阶段排在已声明阶段之后。"""
    stages = tuple(stage_order or _DEFAULT_STAGE_ORDER)
    stage_index = {stage: index for index, stage in enumerate(stages)}
    known_count = len(stage_index)
    return sorted(
        tasks,
        key=lambda task: (
            stage_index.get(task.stage, known_count),
            task.stage,
            task.order,
            task.name,
        ),
    )


def _interval_steps(ctx: SimulationContext, task: LoopTask) -> int:
    """把任务速率折算成最接近的整数仿真步周期，周期下限为一步。"""
    interval = max(1, round(1.0 / (task.rate_hz * ctx.dt)))
    return int(interval)


def _validate_tasks(tasks: Sequence[LoopTask]) -> None:
    """拒绝重复任务名及不存在的前置任务，避免调度时丢失依赖。"""
    names: set[str] = set()
    for task in tasks:
        if task.name in names:
            msg = f"duplicate loop task name {task.name!r}"
            raise ValueError(msg)
        names.add(task.name)
    for task in tasks:
        missing = [name for name in task.wait_for if name not in names]
        if missing:
            msg = f"task {task.name!r} waits for unknown tasks: {missing}"
            raise ValueError(msg)


class SyncLoop:
    """确定性定步长仿真循环。"""

    def __init__(
        self,
        ctx: SimulationContext,
        tasks: Sequence[LoopTask],
        *,
        stage_order: Sequence[str] | None = None,
    ) -> None:
        """按阶段与顺序整理任务、校验依赖并建立统计表。

        Args:
            ctx: 循环共享的仿真上下文。
            tasks: 待调度的任务序列。
            stage_order: 阶段顺序；`None` 使用 `DEFAULT_STAGE_ORDER`。

        Raises:
            ValueError: 任务名重复，或 `wait_for` 引用了未知任务。
        """
        ordered = _sort_tasks(tasks, stage_order=stage_order)
        _validate_tasks(ordered)
        self.ctx = ctx
        """循环共享的仿真上下文。"""
        self.tasks = ordered
        """按阶段、顺序与名称排序后的任务列表。"""
        self.stats = {task.name: LoopStats() for task in ordered}
        """任务名到运行统计 `LoopStats` 的映射。"""

    def run(
        self,
        *,
        duration: float | None = None,
        max_steps: int | None = None,
        stop_when: StopWhen | None = None,
        timeout_wall_s: float | None = None,
    ) -> dict[str, LoopStats]:
        """同步推进仿真直到满足任一停止条件。

        每个步长内按 `tasks` 顺序执行到期任务，随后调用 `ctx.advance()` 前进。

        Args:
            duration: 仿真时长上限，单位秒；`None` 表示不限。
            max_steps: 仿真步数上限；`None` 表示不限。
            stop_when: 接收上下文、返回是否停止的回调；`None` 表示不检查。
            timeout_wall_s: 墙上时钟运行上限，单位秒；超时后以 `timeout_wall_s`
                为原因请求停止；`None` 表示不限。

        Returns:
            任务名到 `LoopStats` 的映射。

        Raises:
            RuntimeError: 同步依赖在同一步内尚未完成。
            TypeError: 任务为异步函数，或返回可等待对象。
        """
        start_wall = time.monotonic()
        while self.ctx.running:
            if max_steps is not None and self.ctx.step >= max_steps:
                break
            if duration is not None and self.ctx.time >= duration:
                break
            if (
                timeout_wall_s is not None
                and time.monotonic() - start_wall > timeout_wall_s
            ):
                self.ctx.request_stop("timeout_wall_s")
                break
            if stop_when is not None and stop_when(self.ctx):
                break

            due = {
                task.name
                for task in self.tasks
                if task.enabled and self.ctx.step % _interval_steps(self.ctx, task) == 0
            }
            completed: set[str] = set()
            for task in self.tasks:
                if task.name not in due:
                    continue
                for dependency in task.wait_for:
                    if dependency in due and dependency not in completed:
                        msg = (
                            f"sync dependency {dependency!r} for task {task.name!r} "
                            "has not completed; check stage/order"
                        )
                        raise RuntimeError(msg)
                if inspect.iscoroutinefunction(task.fn):
                    msg = f"sync loop cannot run async task {task.name!r}"
                    raise TypeError(msg)
                start = time.monotonic()
                result = task.fn(self.ctx)
                if inspect.isawaitable(result):
                    msg = f"sync loop task {task.name!r} returned an awaitable"
                    raise TypeError(msg)
                self.stats[task.name]._record_runtime(time.monotonic() - start)
                completed.add(task.name)

            self.ctx.advance()
        return self.stats


class AsyncRealtimeLoop:
    """基于 asyncio 的尽力而为软实时定步长循环。"""

    def __init__(
        self,
        ctx: SimulationContext,
        tasks: Sequence[LoopTask],
        *,
        stage_order: Sequence[str] | None = None,
    ) -> None:
        """按阶段与顺序整理任务并建立各任务的运行时状态。

        Args:
            ctx: 循环共享的仿真上下文。
            tasks: 待调度的任务序列。
            stage_order: 阶段顺序；`None` 使用 `DEFAULT_STAGE_ORDER`。

        Raises:
            ValueError: 任务名重复，或 `wait_for` 引用了未知任务。
        """
        ordered = _sort_tasks(tasks, stage_order=stage_order)
        _validate_tasks(ordered)
        self.ctx = ctx
        """循环共享的仿真上下文。"""
        self.tasks = ordered
        """按阶段、顺序与名称排序后的任务列表。"""
        self._runtime = {
            task.name: _TaskRuntime(
                task=task,
                interval_steps=_interval_steps(ctx, task),
            )
            for task in ordered
        }

    @property
    def stats(self) -> dict[str, LoopStats]:
        """任务名到运行统计 `LoopStats` 的映射。"""
        return {name: runtime.stats for name, runtime in self._runtime.items()}

    async def run(
        self,
        *,
        duration: float | None = None,
        max_steps: int | None = None,
        stop_when: StopWhen | None = None,
    ) -> dict[str, LoopStats]:
        """按墙上时钟节拍异步推进仿真直到满足任一停止条件。

        每步统计调度滞后与错过截止时间次数，按任务模式与溢出策略调度到期任务，
        并尽力对齐 `ctx.dt` 的实时节拍；退出时取消尚未完成的任务。

        Args:
            duration: 仿真时长上限，单位秒；`None` 表示不限。
            max_steps: 仿真步数上限；`None` 表示不限。
            stop_when: 接收上下文、返回是否停止的回调；`None` 表示不检查。

        Returns:
            任务名到 `LoopStats` 的映射。
        """
        next_tick = time.monotonic()
        try:
            while self.ctx.running:
                if max_steps is not None and self.ctx.step >= max_steps:
                    break
                if duration is not None and self.ctx.time >= duration:
                    break
                if stop_when is not None and stop_when(self.ctx):
                    break

                now = time.monotonic()
                lag = max(0.0, now - next_tick)
                for runtime in self._runtime.values():
                    runtime.stats.max_lag_s = max(runtime.stats.max_lag_s, lag)
                    if lag > self.ctx.dt:
                        runtime.stats.missed_deadlines += 1

                due = {
                    name
                    for name, runtime in self._runtime.items()
                    if runtime.due(self.ctx.step)
                }
                completed: set[str] = set()
                for task in self.tasks:
                    if task.name not in due:
                        continue
                    runtime = self._runtime[task.name]
                    await self._wait_for_dependencies(task, due, completed)
                    await self._schedule_runtime(runtime, completed)

                self.ctx.advance()
                next_tick += self.ctx.dt
                sleep_s = next_tick - time.monotonic()
                if sleep_s > 0.0:
                    await asyncio.sleep(sleep_s)
                else:
                    next_tick = time.monotonic()
            return self.stats
        finally:
            await self._cleanup()

    async def _wait_for_dependencies(
        self,
        task: LoopTask,
        due: set[str],
        completed: set[str],
    ) -> None:
        """等待本轮到期且尚未完成的前置任务，不等待本轮未调度的任务。"""
        for dependency in task.wait_for:
            if dependency not in due or dependency in completed:
                continue
            dep_runtime = self._runtime[dependency]
            await self._wait_runtime(dep_runtime)
            completed.add(dependency)

    async def _schedule_runtime(
        self,
        runtime: _TaskRuntime,
        completed: set[str],
    ) -> None:
        """按阻塞或后台模式调度一次到期任务，并登记依赖完成状态。"""
        task = runtime.task
        if task.mode == "blocking":
            await self._handle_blocking(runtime)
            completed.add(task.name)
            return

        await self._handle_background(runtime)

    async def _handle_blocking(self, runtime: _TaskRuntime) -> None:
        """处理未完成任务的跳过策略，否则等待旧任务后阻塞执行本次任务。"""
        if runtime.active is not None and not runtime.active.done():
            if runtime.task.overrun == "skip":
                runtime.stats.skipped += 1
                return
            if runtime.task.overrun == "cancel_previous":
                runtime.active.cancel()
                runtime.stats.cancelled += 1
            else:
                await self._wait_runtime(runtime)
        runtime.active = asyncio.create_task(self._run_task(runtime))
        await self._wait_runtime(runtime)

    async def _handle_background(self, runtime: _TaskRuntime) -> None:
        """按溢出策略等待、跳过、取消、合并或重叠执行后台任务，维护活动任务所有权。"""
        active = runtime.active
        if active is not None and not active.done():
            policy = runtime.task.overrun
            if policy == "skip":
                runtime.stats.skipped += 1
                return
            if policy == "block":
                await self._wait_runtime(runtime)
            elif policy == "cancel_previous":
                active.cancel()
                runtime.stats.cancelled += 1
            elif policy == "queue_latest":
                runtime.queued_latest = True
                runtime.stats.queued_latest += 1
                return
            elif policy == "allow_overlap":
                runtime.stats.overlaps += 1
                new_task = asyncio.create_task(self._run_task(runtime))
                runtime.active_tasks.add(new_task)
                new_task.add_done_callback(runtime.active_tasks.discard)
                return

        runtime.active = asyncio.create_task(self._run_task(runtime))

    async def _run_task(self, runtime: _TaskRuntime) -> None:
        """调用同步或异步回调并记录耗时；完成后接续被合并的最新请求。"""
        start = time.monotonic()
        runtime.stats.last_started_time = start
        result = runtime.task.fn(self.ctx)
        if inspect.isawaitable(result):
            await result
        finished = time.monotonic()
        runtime.stats.last_finished_time = finished
        runtime.stats._record_runtime(finished - start)
        if runtime.queued_latest:
            runtime.queued_latest = False
            runtime.active = asyncio.create_task(self._run_task(runtime))

    async def _wait_runtime(self, runtime: _TaskRuntime) -> None:
        """等待当前活动任务，并仅在仍拥有该句柄时清空它。"""
        active = runtime.active
        if active is None:
            return
        try:
            await active
        finally:
            if runtime.active is active:
                runtime.active = None

    async def _cleanup(self) -> None:
        """取消并等待本循环仍持有的后台任务，回收协程而不结束调用方事件循环。"""
        pending: list[asyncio.Task[None]] = []
        for runtime in self._runtime.values():
            if runtime.active is not None and not runtime.active.done():
                runtime.active.cancel()
                pending.append(runtime.active)
            for task in list(runtime.active_tasks):
                if not task.done():
                    task.cancel()
                    pending.append(task)
        if pending:
            await asyncio.gather(*pending, return_exceptions=True)


def run_sync(
    ctx: SimulationContext,
    tasks: Sequence[LoopTask],
    *,
    duration: float | None = None,
    max_steps: int | None = None,
    stop_when: StopWhen | None = None,
    timeout_wall_s: float | None = None,
    stage_order: Sequence[str] | None = None,
) -> dict[str, LoopStats]:
    """用 `SyncLoop` 一次性运行同步仿真。

    Args:
        ctx: 循环共享的仿真上下文。
        tasks: 待调度的任务序列。
        duration: 仿真时长上限，单位秒；`None` 表示不限。
        max_steps: 仿真步数上限；`None` 表示不限。
        stop_when: 接收上下文、返回是否停止的回调；`None` 表示不检查。
        timeout_wall_s: 墙上时钟运行上限，单位秒；`None` 表示不限。
        stage_order: 阶段顺序；`None` 使用 `DEFAULT_STAGE_ORDER`。

    Returns:
        任务名到 `LoopStats` 的映射。
    """
    return SyncLoop(ctx, tasks, stage_order=stage_order).run(
        duration=duration,
        max_steps=max_steps,
        stop_when=stop_when,
        timeout_wall_s=timeout_wall_s,
    )


async def run_async_realtime(
    ctx: SimulationContext,
    tasks: Sequence[LoopTask],
    *,
    duration: float | None = None,
    max_steps: int | None = None,
    stop_when: StopWhen | None = None,
    stage_order: Sequence[str] | None = None,
) -> dict[str, LoopStats]:
    """用 `AsyncRealtimeLoop` 一次性运行软实时的异步仿真。

    Args:
        ctx: 循环共享的仿真上下文。
        tasks: 待调度的任务序列。
        duration: 仿真时长上限，单位秒；`None` 表示不限。
        max_steps: 仿真步数上限；`None` 表示不限。
        stop_when: 接收上下文、返回是否停止的回调；`None` 表示不检查。
        stage_order: 阶段顺序；`None` 使用 `DEFAULT_STAGE_ORDER`。

    Returns:
        任务名到 `LoopStats` 的映射。
    """
    return await AsyncRealtimeLoop(ctx, tasks, stage_order=stage_order).run(
        duration=duration,
        max_steps=max_steps,
        stop_when=stop_when,
    )
