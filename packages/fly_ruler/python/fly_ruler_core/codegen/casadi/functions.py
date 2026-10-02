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

    return RuntimeFunctions(
        continuous_fn=cast(StepFn[ArrayT], continuous_call),
        constrain_fn=cast(ConstrainFn[ArrayT], constrain_call),
        discrete_fn=cast(DiscreteFn[ArrayT], discrete_call),
        default_p_fn=default_p_fn,
    )


def _function_set(
    continuous: ca.Function,
    constrain: ca.Function,
    discrete: ca.Function,
    default_p_fn: DefaultPFn[CasadiDMArray] | None,
) -> CasadiFunctionSet:
    numeric = cast(
        RuntimeFunctions[CasadiDMArray],
        _runtime_functions(continuous, constrain, discrete, default_p_fn),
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
            cast(DefaultPFn[CasadiSXArray] | None, sx_default),
        ),
    )
    mx = cast(
        RuntimeFunctions[CasadiMXArray],
        _runtime_functions(
            continuous,
            constrain,
            discrete,
            cast(DefaultPFn[CasadiMXArray] | None, mx_default),
        ),
    )
    return CasadiFunctionSet(
        continuous=continuous,
        constrain=constrain,
        discrete=discrete,
        numeric=numeric,
        sx=sx,
        mx=mx,
    )


def casadi_function_set(
    functions: RuntimeFunctions[CasadiDMArray], description: ModelDescription, dt: float
) -> CasadiFunctionSet:
    import casadi as ca

    sizes = description.spaces
    t = ca.SX.sym("t", 1)
    x = ca.SX.sym("x", sizes["x"].total_size)
    xd = ca.SX.sym("xd", sizes["xd"].total_size)
    u = ca.SX.sym("u", sizes["u"].total_size)
    p = ca.SX.sym("p", sizes["p"].total_size)
    trace_functions = cast(RuntimeFunctions[CasadiArray], functions)
    xdot, xd_next, y, effects = trace_functions.continuous_fn(t, x, xd, u, p)
    if trace_functions.constrain_fn is None or trace_functions.discrete_fn is None:
        raise RuntimeError("CasADi programs require constraint and discrete functions")
    constrained = trace_functions.constrain_fn(t, x, xd, u, p)
    x_next, xd_next_discrete, _, _ = trace_functions.discrete_fn(t, x, xd, u, p)
    _, _, y_next, effects_next = trace_functions.continuous_fn(t + dt, x_next, xd, u, p)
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
    )
    return _function_set(continuous, constrain, discrete, functions.default_p_fn)


def persist_casadi_function_set(
    functions: CasadiFunctionSet, directory: Path
) -> dict[ArtifactFile, Path]:
    directory.mkdir(parents=True, exist_ok=True)
    raw_functions = (
        (ArtifactFile.CONTINUOUS_FUNCTION, "continuous.casadi", functions.continuous),
        (ArtifactFile.CONSTRAIN_FUNCTION, "constrain.casadi", functions.constrain),
        (ArtifactFile.DISCRETE_FUNCTION, "discrete.casadi", functions.discrete),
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
) -> tuple[str, str, str]:
    return (
        functions.continuous.serialize(),
        functions.constrain.serialize(),
        functions.discrete.serialize(),
    )


def restore_casadi_function_set(
    files: dict[ArtifactFile, Path],
    default_p_fn: DefaultPFn[CasadiDMArray] | None,
) -> CasadiFunctionSet:
    import casadi as ca

    return _function_set(
        ca.Function.load(str(files[ArtifactFile.CONTINUOUS_FUNCTION])),
        ca.Function.load(str(files[ArtifactFile.CONSTRAIN_FUNCTION])),
        ca.Function.load(str(files[ArtifactFile.DISCRETE_FUNCTION])),
        default_p_fn,
    )
