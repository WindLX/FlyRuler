from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Generic, NamedTuple, Protocol, TypeVar

from fly_ruler_core.artifacts.casadi import CasadiGraph
from fly_ruler_core.runtime.backend import (
    CasadiDMArray,
    CasadiMXArray,
    CasadiSXArray,
    RuntimeInput,
)

if TYPE_CHECKING:
    import casadi as ca


ArrayT = TypeVar("ArrayT")
ArrayCovT = TypeVar("ArrayCovT", covariant=True)


class ContinuousResult(NamedTuple, Generic[ArrayT]):
    """连续动力学调用返回的状态导数、离散状态、输出与效应。"""

    xdot: ArrayT
    """当前状态的时间导数。"""
    xd_next: ArrayT
    """本步计算的下一离散状态。"""
    y: ArrayT
    """当前状态与输入对应的输出。"""
    effects: ArrayT
    """本步声明的效应值。"""


class DiscreteResult(NamedTuple, Generic[ArrayT]):
    """离散一步函数返回的下一状态、输出与效应。"""

    x_next: ArrayT
    """积分器推进后的连续状态。"""
    xd_next: ArrayT
    """本步更新的离散状态。"""
    y: ArrayT
    """本步输出。"""
    effects: ArrayT
    """本步声明的效应值。"""


class StepFn(Protocol[ArrayT]):
    """连续状态和输出求值函数的调用协议。"""

    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> ContinuousResult[ArrayT]: ...


class DiscreteFn(Protocol[ArrayT]):
    """执行一个离散仿真步的函数调用协议。"""

    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> DiscreteResult[ArrayT]: ...


class FlowFn(Protocol[ArrayT]):
    """按运行时给定时长推进连续状态并保持离散状态的函数协议。"""

    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
        duration_s: float | RuntimeInput[ArrayT],
    ) -> ArrayT: ...


class ConstrainFn(Protocol[ArrayT]):
    """根据状态与其他输入计算约束后状态的调用协议。"""

    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> ArrayT: ...


class ObserveFn(ConstrainFn[ArrayT], Protocol[ArrayT]):
    """只求当前输出的纯函数协议，输入顺序为 t/x/xd/u/p。"""


class DefaultPFn(Protocol[ArrayCovT]):
    """返回扁平参数空间默认值的无参数调用协议。"""

    def __call__(self) -> ArrayCovT: ...


@dataclass(frozen=True)
class RuntimeFunctions(Generic[ArrayT]):
    """单个后端的运行函数集合；流、离散、约束和参数默认函数可以缺省。"""

    continuous_fn: StepFn[ArrayT]
    """连续动力学与输出函数。"""
    discrete_fn: DiscreteFn[ArrayT] | None = None
    """可选的一步离散更新函数。"""
    constrain_fn: ConstrainFn[ArrayT] | None = None
    """可选的状态约束函数。"""
    default_p_fn: DefaultPFn[ArrayT] | None = None
    """可选的参数默认值函数。"""
    flow_fn: FlowFn[ArrayT] | None = None
    """可选的可变时长连续流函数。"""
    observe_fn: ObserveFn[ArrayT] | None = None
    """只计算当前输出，不执行无关动力学、状态转移或效应。"""


@dataclass(frozen=True)
class CasadiFunctionSet:
    """CasADi 数值函数与 SX/MX 符号函数的并列集合。"""

    numeric: RuntimeFunctions[CasadiDMArray]
    """接收数值型 CasADi DM 输入的函数集合。"""
    sx: RuntimeFunctions[CasadiSXArray]
    """接收 CasADi SX 符号输入的函数集合。"""
    mx: RuntimeFunctions[CasadiMXArray]
    """接收 CasADi MX 符号输入的函数集合。"""
    graph: CasadiGraph
    """供运行适配共用的符号函数图。"""

    @property
    def continuous(self) -> ca.Function:
        """返回连续求值的符号入口。"""
        return self.graph.continuous

    @property
    def constrain(self) -> ca.Function:
        """返回约束投影的符号入口。"""
        return self.graph.constrain

    @property
    def discrete(self) -> ca.Function:
        """返回离散推进的符号入口。"""
        return self.graph.discrete

    @property
    def flow(self) -> ca.Function | None:
        """返回可选的物理时间段流符号入口。"""
        return self.graph.flow

    @property
    def observe(self) -> ca.Function | None:
        """返回可选的当前输出观测符号入口。"""
        return self.graph.observe
