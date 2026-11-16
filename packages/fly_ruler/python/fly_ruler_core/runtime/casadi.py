"""将已保存的 CasADi 图绑定为数值和 SX/MX 调用适配。"""

from __future__ import annotations

from collections.abc import Callable
from math import isfinite
from typing import cast

import casadi as ca

from fly_ruler_core.artifacts.casadi import CasadiGraph

from .backend import (
    CasadiArray,
    CasadiDMArray,
    CasadiMXArray,
    CasadiSXArray,
    RuntimeInput,
)
from .functions import (
    CasadiFunctionSet,
    ConstrainFn,
    ContinuousResult,
    DefaultPFn,
    DiscreteFn,
    DiscreteResult,
    FlowFn,
    ObserveFn,
    RuntimeFunctions,
    StepFn,
)

type CasadiCallValue = bool | int | float | CasadiArray


def _call_function(
    function: ca.Function,
    t: CasadiCallValue,
    x: CasadiCallValue,
    xd: CasadiCallValue,
    u: CasadiCallValue,
    p: CasadiCallValue,
) -> object:
    """在 CasADi 调用边界接收五个 ABI 输入，不把符号结果转换为宿主数值。"""
    call = cast(Callable[..., object], function)
    return call(t, x, xd, u, p)


def _runtime_functions[ArrayT](
    continuous: ca.Function,
    constrain: ca.Function,
    discrete: ca.Function,
    flow: ca.Function | None,
    default_p_fn: DefaultPFn[ArrayT] | None,
    observe: ca.Function | None = None,
) -> RuntimeFunctions[ArrayT]:
    """为已有 CasADi 函数建立本次绑定的类型化调用适配，不重新构图。"""

    def continuous_call(
        t: float | RuntimeInput[ArrayT],
        x: RuntimeInput[ArrayT],
        xd: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> ContinuousResult[ArrayT]:
        """保持后端数组种类，把已有连续函数结果包装为四类命名结果。"""
        return ContinuousResult(
            *cast(
                tuple[ArrayT, ArrayT, ArrayT, ArrayT],
                _call_function(
                    continuous,
                    cast(CasadiCallValue, t),
                    cast(CasadiCallValue, x),
                    cast(CasadiCallValue, xd),
                    cast(CasadiCallValue, u),
                    cast(CasadiCallValue, p),
                ),
            )
        )

    def constrain_call(
        t: float | RuntimeInput[ArrayT],
        x: RuntimeInput[ArrayT],
        xd: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> ArrayT:
        """调用已有状态约束图，保留返回的数值或符号种类。"""
        return cast(
            ArrayT,
            _call_function(
                constrain,
                cast(CasadiCallValue, t),
                cast(CasadiCallValue, x),
                cast(CasadiCallValue, xd),
                cast(CasadiCallValue, u),
                cast(CasadiCallValue, p),
            ),
        )

    def discrete_call(
        t: float | RuntimeInput[ArrayT],
        x: RuntimeInput[ArrayT],
        xd: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> DiscreteResult[ArrayT]:
        """调用已有离散图，按新连续状态、离散状态、输出和效应组织结果。"""
        return DiscreteResult(
            *cast(
                tuple[ArrayT, ArrayT, ArrayT, ArrayT],
                _call_function(
                    discrete,
                    cast(CasadiCallValue, t),
                    cast(CasadiCallValue, x),
                    cast(CasadiCallValue, xd),
                    cast(CasadiCallValue, u),
                    cast(CasadiCallValue, p),
                ),
            )
        )

    def flow_call(
        t: float | RuntimeInput[ArrayT],
        x: RuntimeInput[ArrayT],
        xd: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
        duration_s: float | RuntimeInput[ArrayT],
    ) -> ArrayT:
        """调用可用的连续流图并传入持续秒数，缺失入口时明确失败。"""
        if flow is None:
            raise RuntimeError("CasADi flow function is unavailable")
        if not isinstance(duration_s, (ca.SX, ca.MX)):
            duration = cast(Callable[[object], ca.DM], ca.DM)(duration_s)
            if (
                duration.numel() != 1
                or not isfinite(float(duration))
                or float(duration) < 0
            ):
                raise ValueError("flow duration_s must be a finite nonnegative scalar")
        call = cast(Callable[..., object], flow)
        return cast(
            ArrayT,
            call(
                cast(CasadiCallValue, t),
                cast(CasadiCallValue, x),
                cast(CasadiCallValue, xd),
                cast(CasadiCallValue, u),
                cast(CasadiCallValue, p),
                cast(CasadiCallValue, duration_s),
            ),
        )

    def observe_call(
        t: float | RuntimeInput[ArrayT],
        x: RuntimeInput[ArrayT],
        xd: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> ArrayT:
        """仅调用保存的观测图，缺少该能力时明确失败，不回退到完整求值。"""
        if observe is None:
            raise RuntimeError("CasADi observe function is unavailable")
        return cast(
            ArrayT,
            _call_function(
                observe,
                cast(CasadiCallValue, t),
                cast(CasadiCallValue, x),
                cast(CasadiCallValue, xd),
                cast(CasadiCallValue, u),
                cast(CasadiCallValue, p),
            ),
        )

    return RuntimeFunctions(
        observe_fn=cast(ObserveFn[ArrayT], observe_call)
        if observe is not None
        else None,
        continuous_fn=cast(StepFn[ArrayT], continuous_call),
        constrain_fn=cast(ConstrainFn[ArrayT], constrain_call),
        discrete_fn=cast(DiscreteFn[ArrayT], discrete_call),
        default_p_fn=default_p_fn,
        flow_fn=cast(FlowFn[ArrayT], flow_call) if flow is not None else None,
    )


def _bind_graph(
    graph: CasadiGraph, default_p_fn: DefaultPFn[CasadiDMArray] | None
) -> CasadiFunctionSet:
    """从已有符号图建立本次绑定独有的调用适配，不重新构图。"""
    continuous, constrain, discrete, flow, observe = (
        graph.continuous,
        graph.constrain,
        graph.discrete,
        graph.flow,
        graph.observe,
    )
    numeric = cast(
        RuntimeFunctions[CasadiDMArray],
        _runtime_functions(
            continuous, constrain, discrete, flow, default_p_fn, observe
        ),
    )
    if default_p_fn is None:
        sx_default = None
        mx_default = None
    else:

        def sx_default() -> CasadiSXArray:
            """把数值参数默认值提升为 SX，不引入自由符号参数。"""
            return ca.SX(default_p_fn())

        def mx_default() -> CasadiMXArray:
            """把数值参数默认值提升为 MX，保持保存参数的规范顺序。"""
            return ca.MX(default_p_fn())

    sx = cast(
        RuntimeFunctions[CasadiSXArray],
        _runtime_functions(
            continuous,
            constrain,
            discrete,
            flow,
            cast(DefaultPFn[CasadiSXArray] | None, sx_default),
            observe,
        ),
    )
    mx = cast(
        RuntimeFunctions[CasadiMXArray],
        _runtime_functions(
            continuous,
            constrain,
            discrete,
            flow,
            cast(DefaultPFn[CasadiMXArray] | None, mx_default),
            observe,
        ),
    )
    return CasadiFunctionSet(
        graph=graph,
        numeric=numeric,
        sx=sx,
        mx=mx,
    )
