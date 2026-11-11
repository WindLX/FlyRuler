"""Bind saved CasADi graphs to numeric and SX/MX call adapters."""

from __future__ import annotations

from collections.abc import Callable
from typing import cast

import casadi as ca

from fly_ruler_core.artifacts.casadi import CasadiGraph
from fly_ruler_core.runtime.backend import (
    CasadiArray,
    CasadiDMArray,
    CasadiMXArray,
    CasadiSXArray,
    RuntimeInput,
)
from fly_ruler_core.runtime.functions import (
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


def bind_graph(
    graph: CasadiGraph, default_p_fn: DefaultPFn[CasadiDMArray] | None
) -> CasadiFunctionSet:
    """Create per-binding call adapters without rebuilding a symbolic graph."""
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
        graph=graph,
        numeric=numeric,
        sx=sx,
        mx=mx,
    )


__all__: list[str] = []
