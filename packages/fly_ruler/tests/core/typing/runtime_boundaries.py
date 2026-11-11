"""Static regressions for host/backend runtime boundaries.

This module is checked by mypy but is not a pytest test.  It captures the
downstream use case that motivated the boundary: a CasADi-compiled model may
decode a NumPy trim state without pretending that ``np.ndarray`` is itself a
``CasadiArray``.
"""

from pathlib import Path
from typing import Any, assert_type

import fly_ruler_core as core
import numpy as np
from fly_ruler_core import runtime
from fly_ruler_core.backend_spec import Backend
from fly_ruler_core.runtime import CasadiArray, NumpyArray, RuntimeInstance
from fly_ruler_core.targets import PythonTarget


class SymbolicArray:
    """Non-Any stand-in proving host reads do not collapse to backend type."""


def restore_with_explicit_backend(
    artifact: Path, backend: Backend[SymbolicArray]
) -> RuntimeInstance[SymbolicArray]:
    generated = core.compiler.compile(
        core.artifacts.read_program(artifact), target=PythonTarget(backend)
    )
    model = runtime.bind(generated)
    assert_type(model, RuntimeInstance[SymbolicArray])
    return model


def read_host_state_from_symbolic_model(
    model: RuntimeInstance[SymbolicArray], state: NumpyArray
) -> dict[str, NumpyArray]:
    values = model.x.read(state, by="path")
    assert_type(values, dict[str, NumpyArray])
    return values


def transfer_symbolic_result_to_host(
    model: RuntimeInstance[SymbolicArray], state: SymbolicArray
) -> NumpyArray:
    host = model.to_numpy(state)
    assert_type(host, NumpyArray)
    return host


def read_numpy_trim_state(
    model: RuntimeInstance[CasadiArray], state: np.ndarray
) -> dict[str, np.ndarray[Any, Any]]:
    return model.x.read(state, by="path")


def evaluate_casadi_model_at_numpy_operating_point(
    model: RuntimeInstance[CasadiArray],
    state: NumpyArray,
    discrete_state: NumpyArray,
    inputs: NumpyArray,
    parameters: NumpyArray,
) -> tuple[CasadiArray, CasadiArray, CasadiArray, CasadiArray]:
    return model.continuous_fn(
        0.0,
        state,
        discrete_state,
        inputs,
        parameters,
    )
