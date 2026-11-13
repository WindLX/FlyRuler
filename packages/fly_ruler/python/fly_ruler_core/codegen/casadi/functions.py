"""从生成的符号追踪入口装配规范 CasADi 图，不执行本机构建。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING, cast

import casadi as ca

from fly_ruler_core.artifacts.casadi import CasadiGraph
from fly_ruler_core.runtime.backend import (
    CasadiArray,
    CasadiDMArray,
)
from fly_ruler_core.runtime.functions import (
    ConstrainFn,
    DiscreteResult,
    RuntimeFunctions,
)

if TYPE_CHECKING:
    from fly_ruler_core.model.description import ModelDescription


type _CasadiCallValue = bool | int | float | CasadiArray


@dataclass(frozen=True)
class _CasadiTraceFunctions:
    """生成模块的窄追踪入口；积分与离散装配接受符号内核依赖。"""

    dynamics: ConstrainFn[CasadiArray]
    integrate: Callable[..., CasadiArray]
    discrete: Callable[..., DiscreteResult[CasadiArray]]


def _build_graph(
    functions: RuntimeFunctions[CasadiDMArray],
    description: ModelDescription,
    *,
    trace: _CasadiTraceFunctions,
    share_cubic_axes: bool = False,
    resource_input: ca.MX | None = None,
) -> CasadiGraph:
    """装配规范符号入口；固定资源不作为微分变量。"""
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
    return CasadiGraph(continuous, constrain, discrete, flow, observe)
