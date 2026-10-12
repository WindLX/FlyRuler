from __future__ import annotations

import os
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, cast

from ...artifacts import ArtifactFile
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
    RuntimeFunctions,
    StepFn,
)

if TYPE_CHECKING:
    import casadi as ca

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

    return RuntimeFunctions(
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
) -> CasadiFunctionSet:
    numeric = cast(
        RuntimeFunctions[CasadiDMArray],
        _runtime_functions(continuous, constrain, discrete, flow, default_p_fn),
    )
    if default_p_fn is None:
        sx_default = None
        mx_default = None
    else:

        def sx_default() -> CasadiSXArray:
            import casadi as ca

            return ca.SX(default_p_fn())

        def mx_default() -> CasadiMXArray:
            import casadi as ca

            return ca.MX(default_p_fn())

    sx = cast(
        RuntimeFunctions[CasadiSXArray],
        _runtime_functions(
            continuous,
            constrain,
            discrete,
            flow,
            cast(DefaultPFn[CasadiSXArray] | None, sx_default),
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
        ),
    )
    return CasadiFunctionSet(
        continuous=continuous,
        constrain=constrain,
        discrete=discrete,
        flow=flow,
        numeric=numeric,
        sx=sx,
        mx=mx,
    )


def casadi_function_set(
    functions: RuntimeFunctions[CasadiDMArray],
    description: ModelDescription,
    dt: float,
    *,
    share_cubic_axes: bool = False,
) -> CasadiFunctionSet:
    import casadi as ca

    sizes = description.spaces
    t = ca.SX.sym("t", 1)
    x = ca.SX.sym("x", sizes["x"].total_size)
    xd = ca.SX.sym("xd", sizes["xd"].total_size)
    u = ca.SX.sym("u", sizes["u"].total_size)
    p = ca.SX.sym("p", sizes["p"].total_size)
    duration_s = ca.SX.sym("duration_s")
    trace_functions = cast(RuntimeFunctions[CasadiArray], functions)
    xdot, xd_next, y, effects = trace_functions.continuous_fn(t, x, xd, u, p)
    if trace_functions.constrain_fn is None or trace_functions.discrete_fn is None:
        raise RuntimeError("CasADi programs require constraint and discrete functions")
    constrained = trace_functions.constrain_fn(t, x, xd, u, p)
    if trace_functions.flow_fn is None:
        raise RuntimeError("CasADi programs require a flow function")
    x_next, xd_next_discrete, y_next, effects_next = trace_functions.discrete_fn(
        t, x, xd, u, p
    )
    continuous = ca.Function(
        "continuous_fn",
        [t, x, xd, u, p],
        [
            ca.densify(cast(ca.SX, xdot)),
            ca.densify(cast(ca.SX, xd_next)),
            ca.densify(cast(ca.SX, y)),
            ca.densify(cast(ca.SX, effects)),
        ],
        ["t", "x", "xd", "u", "p"],
        ["xdot", "xd_next", "y", "effects"],
        {"cse": share_cubic_axes},
    )
    constrain = ca.Function(
        "constrain_fn",
        [t, x, xd, u, p],
        [ca.densify(cast(ca.SX, constrained))],
        ["t", "x", "xd", "u", "p"],
        ["x_constrained"],
    )
    discrete = ca.Function(
        "discrete_fn",
        [t, x, xd, u, p],
        [
            ca.densify(cast(ca.SX, x_next)),
            ca.densify(cast(ca.SX, xd_next_discrete)),
            ca.densify(cast(ca.SX, y_next)),
            ca.densify(cast(ca.SX, effects_next)),
        ],
        ["t", "x", "xd", "u", "p"],
        ["x_next", "xd_next", "y", "effects"],
        {"cse": share_cubic_axes},
    )
    # SX if_else selects values but evaluates both branches. Wrap the traced
    # integration in an MX switch so zero duration skips dynamics and projection.
    # Keep the call node when users compose an SX graph from this function.
    integrated = ca.Function(
        "flow_integrated",
        [t, x, xd, u, p, duration_s],
        [ca.densify(cast(ca.SX, trace_functions.flow_fn(t, x, xd, u, p, duration_s)))],
        {"cse": share_cubic_axes},
    )
    flow_inputs = [
        ca.MX.sym("t", 1),
        ca.MX.sym("x", sizes["x"].total_size),
        ca.MX.sym("xd", sizes["xd"].total_size),
        ca.MX.sym("u", sizes["u"].total_size),
        ca.MX.sym("p", sizes["p"].total_size),
        ca.MX.sym("duration_s", 1),
    ]
    flowed = ca.if_else(
        flow_inputs[-1] == 0.0, flow_inputs[1], integrated(*flow_inputs), True
    )
    flow = ca.Function(
        "flow_fn",
        flow_inputs,
        [ca.densify(flowed)],
        ["t", "x", "xd", "u", "p", "duration_s"],
        ["x_flow"],
        {"never_inline": True},
    )
    return _function_set(continuous, constrain, discrete, flow, functions.default_p_fn)


def persist_casadi_function_set(
    functions: CasadiFunctionSet, directory: Path
) -> dict[ArtifactFile, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    raw_functions: list[tuple[ArtifactFile, str, ca.Function]] = [
        (ArtifactFile.CONTINUOUS_FUNCTION, "continuous.casadi", functions.continuous),
        (ArtifactFile.CONSTRAIN_FUNCTION, "constrain.casadi", functions.constrain),
        (ArtifactFile.DISCRETE_FUNCTION, "discrete.casadi", functions.discrete),
    ]
    if functions.flow is not None:
        raw_functions.append(
            (ArtifactFile.FLOW_FUNCTION, "flow.casadi", functions.flow)
        )
    files: dict[ArtifactFile, Path] = {}
    for role, name, function in raw_functions:
        path = directory / name
        staging = path.with_name(f".{path.name}.{os.getpid()}.tmp")
        function.save(str(staging))
        staging.replace(path)
        files[role] = path
    return files


def casadi_function_serializations(
    functions: CasadiFunctionSet,
) -> tuple[str, ...]:
    serializations = (
        functions.continuous.serialize(),
        functions.constrain.serialize(),
        functions.discrete.serialize(),
    )
    if functions.flow is None:
        return serializations
    return (*serializations, functions.flow.serialize())


def restore_casadi_function_set(
    files: dict[ArtifactFile, Path],
    default_p_fn: DefaultPFn[CasadiDMArray] | None,
) -> CasadiFunctionSet:
    import casadi as ca

    flow_path = files.get(ArtifactFile.FLOW_FUNCTION)
    flow = ca.Function.load(str(flow_path)) if flow_path is not None else None
    return _function_set(
        ca.Function.load(str(files[ArtifactFile.CONTINUOUS_FUNCTION])),
        ca.Function.load(str(files[ArtifactFile.CONSTRAIN_FUNCTION])),
        ca.Function.load(str(files[ArtifactFile.DISCRETE_FUNCTION])),
        flow,
        default_p_fn,
    )
