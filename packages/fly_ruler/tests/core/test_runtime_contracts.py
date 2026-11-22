from __future__ import annotations

import casadi as ca
import numpy as np
import pytest
from fly_ruler_core.artifacts.target import (
    NativeAbi,
    NativeOptions,
    TargetDescription,
    TargetKind,
)
from fly_ruler_core.model.layout import (
    VariableInfo,
)
from fly_ruler_core.runtime.backend import (
    _CasADiDMRuntime,
    _CasADiMXRuntime,
    _CasADiSXRuntime,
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


def test_batch_provenance_requires_a_positive_batch_size() -> None:
    from fly_ruler_core.artifacts import OptimizationReport

    optimization = OptimizationReport(False, (), ())
    provenance = TargetDescription(
        TargetKind.NATIVE_BATCH,
        "native",
        "test-key",
        optimization,
        batch_size=4,
        native_options=NativeOptions(4, None, "Release", "embedded", "inherit"),
        abi=NativeAbi("Linux", "x86_64", "test"),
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
