from typing import assert_type, cast

import numpy as np
from fly_ruler_core import ModelSettings
from fly_ruler_core.artifacts.target import TargetDescription, TargetKind
from fly_ruler_core.model.description import ModelDescription, VariableInfo
from fly_ruler_core.model.program import ModelProgram
from fly_ruler_core.runtime.backend import CasadiDMArray, CasadiSXArray, RuntimeInput
from fly_ruler_core.runtime.functions import (
    ContinuousResult,
    DiscreteFn,
    DiscreteResult,
    RuntimeFunctions,
    StepFn,
)
from fly_ruler_core.runtime.instance import CasadiModel, RuntimeInstance
from fly_ruler_core.runtime.variable import VariableView
from numpy.typing import NDArray


def continuous(
    t: float | RuntimeInput[NDArray[np.float64]],
    x: RuntimeInput[NDArray[np.float64]],
    xd: RuntimeInput[NDArray[np.float64]],
    u: RuntimeInput[NDArray[np.float64]],
    p: RuntimeInput[NDArray[np.float64]],
) -> ContinuousResult[NDArray[np.float64]]:
    return ContinuousResult(x, xd, u, p)


def discrete(
    t: float | RuntimeInput[NDArray[np.float64]],
    x: RuntimeInput[NDArray[np.float64]],
    xd: RuntimeInput[NDArray[np.float64]],
    u: RuntimeInput[NDArray[np.float64]],
    p: RuntimeInput[NDArray[np.float64]],
) -> DiscreteResult[NDArray[np.float64]]:
    return DiscreteResult(x, xd, u, p)


functions = RuntimeFunctions[NDArray[np.float64]](
    continuous_fn=cast(StepFn[NDArray[np.float64]], continuous),
    discrete_fn=cast(DiscreteFn[NDArray[np.float64]], discrete),
)
result = functions.continuous_fn(
    0.0, np.zeros(1), np.zeros(1), np.zeros(1), np.zeros(1)
)
assert_type(result, ContinuousResult[NDArray[np.float64]])
assert_type(functions.discrete_fn, DiscreteFn[NDArray[np.float64]] | None)

info = VariableInfo(
    name="state",
    path="Root::state",
    kind="x",
    dim=(2,),
    unit="",
    description="",
    start=1,
    size=2,
    has_default=False,
)
assert_type(info.stop, int)
assert_type(info.slice, slice)

description: ModelDescription
program: ModelProgram
settings: ModelSettings
provenance: TargetDescription
model: RuntimeInstance[NDArray[np.float64]]
kind = TargetKind.NATIVE


def casadi_function_views(model: CasadiModel) -> None:
    assert_type(model.functions, RuntimeFunctions[CasadiDMArray])
    assert_type(model.continuous_fn, StepFn[CasadiDMArray])
    assert_type(model.sx.continuous_fn, StepFn[CasadiSXArray])
    assert_type(model.sx.x, VariableView[CasadiSXArray])
