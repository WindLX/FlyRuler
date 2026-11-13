"""为离散编译模型构造标准循环任务的辅助函数。"""

from __future__ import annotations

from typing import Protocol, cast

from .context import SimulationContext
from .task import LoopTask


class _DiscreteModel[ValueT](Protocol):
    """循环所需的最小离散推进契约；四个返回项按 x、xd、y、effects 排列。"""

    def discrete_fn(
        self, t: float, x: ValueT, xd: ValueT, u: ValueT, p: ValueT
    ) -> tuple[object, object, object, object]:
        """在调用方时间与输入上推进一次，不维护循环上下文。"""
        ...


def make_discrete_model_task[ValueT](
    model: _DiscreteModel[ValueT],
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
    """构造每次调用推进一次离散模型的循环任务。

    回调从 `ctx.state` 按键取出 `x`、`xd`、`u`、`p`，调用 `model.discrete_fn`，
    再把返回的 `x`、`xd`、`y`、`effects` 写回 `ctx.state`。

    Args:
        model: 提供 `discrete_fn` 的已编译模型。
        name: 任务名称，默认 `model`。
        rate_hz: 任务执行速率，单位赫兹。
        x_key: `ctx.state` 中连续状态的键，默认 `x`。
        xd_key: `ctx.state` 中离散状态的键，默认 `xd`。
        u_key: `ctx.state` 中输入的键，默认 `u`。
        p_key: `ctx.state` 中参数的键，默认 `p`。
        y_key: `ctx.state` 中输出的键，默认 `y`。
        effects_key: `ctx.state` 中效果量的键，默认 `effects`。
        stage: 任务所属阶段，默认 `dynamics`。
        order: 同阶段内的排序键，默认 0。
        wait_for: 需要先完成的任务名序列，默认空元组。

    Returns:
        可用于 `SyncLoop` 或 `AsyncRealtimeLoop` 的 `LoopTask`。
    """

    def step_model(ctx: SimulationContext) -> None:
        """从开放状态字典读取本模型的输入，再替换本次返回的四个状态项。"""
        x, xd, y, effects = model.discrete_fn(
            ctx.time,
            cast(ValueT, ctx.state[x_key]),
            cast(ValueT, ctx.state[xd_key]),
            cast(ValueT, ctx.state[u_key]),
            cast(ValueT, ctx.state[p_key]),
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
