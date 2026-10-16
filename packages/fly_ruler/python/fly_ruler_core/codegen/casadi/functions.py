from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

import casadi as ca

from ...runtime.backend import (
    CasadiArray,
    CasadiDMArray,
    CasadiMXArray,
    CasadiSXArray,
    RuntimeInput,
)
from ...runtime.functions import (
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

if TYPE_CHECKING:
    from ...runtime.model import ModelDescription

type CasadiCallValue = bool | int | float | CasadiArray


def _call_function(
    function: ca.Function,
    t: CasadiCallValue,
    x: CasadiCallValue,
    xd: CasadiCallValue,
    u: CasadiCallValue,
    p: CasadiCallValue,
) -> object:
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
    def continuous_call(
        t: float | RuntimeInput[ArrayT],
        x: RuntimeInput[ArrayT],
        xd: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> ContinuousResult[ArrayT]:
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
        if flow is None:
            raise RuntimeError("CasADi flow function is unavailable")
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


def _function_set(
    continuous: ca.Function,
    constrain: ca.Function,
    discrete: ca.Function,
    flow: ca.Function | None,
    default_p_fn: DefaultPFn[CasadiDMArray] | None,
    observe: ca.Function | None = None,
) -> CasadiFunctionSet:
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
            return ca.SX(default_p_fn())

        def mx_default() -> CasadiMXArray:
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
        observe=observe,
        continuous=continuous,
        constrain=constrain,
        discrete=discrete,
        flow=flow,
        numeric=numeric,
        sx=sx,
        mx=mx,
    )


@dataclass(frozen=True)
class CasadiTraceFunctions:
    """生成模块的窄追踪入口；积分与离散装配接受符号内核依赖。"""

    dynamics: ConstrainFn[CasadiArray]
    integrate: Callable[..., CasadiArray]
    discrete: Callable[..., DiscreteResult[CasadiArray]]


def casadi_function_set(
    functions: RuntimeFunctions[CasadiDMArray],
    description: ModelDescription,
    *,
    trace: CasadiTraceFunctions,
    share_cubic_axes: bool = False,
    resource_input: ca.MX | None = None,
) -> CasadiFunctionSet:
    sizes = description.spaces
    inputs = [ca.MX.sym("t", 1)] + [
        ca.MX.sym(name, sizes[name].total_size) for name in ("x", "xd", "u", "p")
    ]
    t, x, xd, u, p = inputs
    duration = ca.MX.sym("duration_s")
    trace_functions = cast(RuntimeFunctions[CasadiArray], functions)
    if trace_functions.constrain_fn is None:
        raise RuntimeError("CasADi programs require a constraint function")
    names = ["t", "x", "xd", "u", "p"]
    resources = [] if resource_input is None else [resource_input]
    internal_inputs = [*inputs, *resources]
    internal_names = [*names, *(["native_resources"] if resources else [])]
    # Fixed assets are dependencies, not differentiation variables. This also
    # prevents AD kernels from allocating arena-sized resource tangent inputs.
    differentiable: dict[str, bool | list[bool]] = (
        {"is_diff_in": [True] * 5 + [False]} if resources else {}
    )
    assembly_options: dict[str, bool | list[bool]] = {
        "cse": share_cubic_axes,
        **differentiable,
    }
    options: dict[str, bool | list[bool]] = {**assembly_options, "never_inline": True}
    flow_options: dict[str, bool | list[bool]] = {
        "cse": share_cubic_axes,
        "never_inline": True,
        **({"is_diff_in": [True] * 6 + [False]} if resources else {}),
    }
    # 只在资源、RHS 和积分体上保留调用。最外层四输出装配允许 SX 调用方
    # 消除未消费的输出，避免高阶 AD 连带计算无用的观测 Jacobian。
    continuous = ca.Function(
        "continuous_fn",
        internal_inputs,
        [
            ca.densify(cast(ca.MX, v))
            for v in trace_functions.continuous_fn(t, x, xd, u, p)
        ],
        internal_names,
        ["xdot", "xd_next", "y", "effects"],
        assembly_options,
    )
    constrain = ca.Function(
        "constrain_fn",
        internal_inputs,
        [ca.densify(cast(ca.MX, trace_functions.constrain_fn(t, x, xd, u, p)))],
        internal_names,
        ["x_constrained"],
        options,
    )
    # 每个 RK stage 只调用同一个 RHS，在各自的 t/x 上重新求值。
    # 该闭包来自 dynamics slice，不包含传感器观测与历史提交。
    dynamics = ca.Function(
        "dynamics_fn",
        internal_inputs,
        [ca.densify(cast(ca.MX, trace.dynamics(t, x, xd, u, p)))],
        internal_names,
        ["xdot"],
        options,
    )
    integrated = ca.Function(
        "flow_integrated",
        [*inputs, duration, *resources],
        [
            ca.densify(
                cast(
                    ca.MX,
                    trace.integrate(
                        *inputs,
                        duration,
                        _rhs_fn=lambda *args: dynamics(*args, *resources),
                        _constrain_fn=lambda *args: constrain(*args, *resources),
                    ),
                )
            )
        ],
        flow_options,
    )
    # 真正的 MX switch 在 h=0 时不运行 RHS 或约束；SX 调用保留边界。
    flowed = ca.if_else(
        duration == 0.0, x, integrated(*inputs, duration, *resources), True
    )
    flow = ca.Function(
        "flow_fn",
        [*inputs, duration, *resources],
        [ca.densify(flowed)],
        [*names, "duration_s", *(["native_resources"] if resources else [])],
        ["x_flow"],
        flow_options,
    )
    discrete = ca.Function(
        "discrete_fn",
        internal_inputs,
        [
            ca.densify(cast(ca.MX, v))
            for v in trace.discrete(
                *inputs, _flow_fn=lambda *args: flow(*args, *resources)
            )
        ],
        internal_names,
        ["x_next", "xd_next", "y", "effects"],
        assembly_options,
    )
    observe = None
    if trace_functions.observe_fn is not None:
        observe = ca.Function(
            "observe_fn",
            internal_inputs,
            [ca.densify(cast(ca.MX, trace_functions.observe_fn(t, x, xd, u, p)))],
            internal_names,
            ["y"],
            options,
        )
    return _function_set(
        continuous, constrain, discrete, flow, functions.default_p_fn, observe
    )
