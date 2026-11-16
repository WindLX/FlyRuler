from __future__ import annotations

from dataclasses import FrozenInstanceError

import casadi as ca
import numpy as np
import pytest
from fly_ruler_core.artifacts.target import TargetDescription, TargetKind
from fly_ruler_core.model.layout import (
    ModelLayout,
    StatePairInfo,
    VariableInfo,
    VariableSpaceLayout,
)
from fly_ruler_core.runtime.backend import (
    _CasADiDMRuntime,
    _CasADiMXRuntime,
    _CasADiSXRuntime,
)
from fly_ruler_core.runtime.functions import (
    ContinuousResult,
    DiscreteResult,
    RuntimeFunctions,
)


def _info(
    name: str,
    path: str,
    kind: str,
    start: int,
    size: int,
    dim: tuple[int, ...],
    *,
    has_default: bool = False,
) -> VariableInfo:
    return VariableInfo(
        name=name,
        path=path,
        kind=kind,
        dim=dim,
        unit="",
        description="",
        start=start,
        size=size,
        has_default=has_default,
    )


def test_function_results_are_named_tuple_abi() -> None:
    zeros = np.zeros(1)
    continuous = ContinuousResult(zeros, zeros, zeros, zeros)
    discrete = DiscreteResult(zeros, zeros, zeros, zeros)
    assert continuous.xdot is zeros
    assert continuous[1] is zeros
    assert discrete.x_next is zeros
    assert discrete.effects is zeros


def test_description_freezes_spaces_and_preserves_storage_tangent_pair() -> None:
    storage = _info("rotation", "Root.plant::rotation", "x", 0, 4, (4,))
    tangent = _info("rotation", "Root.plant::rotation", "xdot", 0, 3, (3,))
    description = ModelLayout(
        name="test",
        execution_order=("Root.plant",),
        spaces={
            "x": VariableSpaceLayout("x", 4, (storage,)),
            "xdot": VariableSpaceLayout("xdot", 3, (tangent,)),
        },
        state_pairs=(StatePairInfo(storage, tangent),),
    )
    assert description.spaces["x"].infos == (storage,)
    assert description.state_pairs[0].storage.slice == slice(0, 4)
    with pytest.raises(TypeError):
        description.spaces["p"] = VariableSpaceLayout("p", 0, ())
    with pytest.raises(FrozenInstanceError):
        storage.start = 10


def test_runtime_functions_are_frozen() -> None:
    def continuous(
        t: float, x: np.ndarray, xd: np.ndarray, u: np.ndarray, p: np.ndarray
    ):
        return ContinuousResult(x, xd, u, p)

    functions = RuntimeFunctions(continuous_fn=continuous)
    assert functions.continuous_fn(0.0, *(np.zeros(1) for _ in range(4))).y.shape == (
        1,
    )
    with pytest.raises(FrozenInstanceError):
        functions.default_p_fn = continuous


def test_batch_provenance_requires_a_positive_batch_size() -> None:
    from fly_ruler_core.artifacts import OptimizationReport

    optimization = OptimizationReport(False, (), ())
    provenance = TargetDescription(
        TargetKind.NATIVE_BATCH, "native", "test-key", optimization, batch_size=4
    )
    assert provenance.batch_size == 4
    with pytest.raises(ValueError, match="requires batch_size"):
        TargetDescription(TargetKind.NATIVE_BATCH, "native", "test-key", optimization)
    with pytest.raises(ValueError, match="only valid"):
        TargetDescription(
            TargetKind.NATIVE, "native", "test-key", optimization, batch_size=4
        )


@pytest.mark.parametrize(
    "runtime", (_CasADiDMRuntime, _CasADiSXRuntime, _CasADiMXRuntime)
)
def test_casadi_typed_runtime_preserves_row_major_matrix_layout(runtime) -> None:
    value = runtime.array([[1.0, 2.0], [3.0, 4.0]], (2, 2))
    flat = runtime.flatten(value)
    evaluated = ca.Function("runtime_layout", [], [flat])()["o0"]
    np.testing.assert_array_equal(
        np.asarray(evaluated).reshape(-1), np.array([1.0, 2.0, 3.0, 4.0])
    )
    restored = runtime.reshape(flat, (2, 2))
    evaluated_restored = ca.Function("runtime_restore", [], [restored])()["o0"]
    np.testing.assert_array_equal(
        np.asarray(evaluated_restored), np.array([[1.0, 2.0], [3.0, 4.0]])
    )
