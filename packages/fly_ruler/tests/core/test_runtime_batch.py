from __future__ import annotations

import numpy as np
import pytest
from fly_ruler_core.model.description import VariableInfo
from fly_ruler_core.runtime.batch import BatchVariableView, _shared_time_scalar
from fly_ruler_core.runtime.native import _normalize_native_output, _shared_time_buffer


def _info(
    name: str, path: str, start: int, size: int, dim: tuple[int, ...]
) -> VariableInfo:
    return VariableInfo(
        name=name,
        path=path,
        kind="u",
        dim=dim,
        unit="",
        description="",
        start=start,
        size=size,
        has_default=False,
    )


def test_batch_build_and_read_preserve_per_sample_row_major_values() -> None:
    matrix = _info("matrix", "Root::matrix", 0, 4, (2, 2))
    scalar = _info("scalar", "Root::scalar", 4, 1, (1,))
    view = BatchVariableView(
        infos=(matrix, scalar), total_size=5, batch_size=2, kind="u"
    )
    assert view.keys == (matrix.path, scalar.path)
    assert view[scalar.name].slice == slice(4, 5)
    flat = view.build(
        {
            matrix: np.array([[[1, 2], [3, 4]], [[5, 6], [7, 8]]]),
            scalar.path: np.array([[9], [10]]),
        }
    )
    np.testing.assert_array_equal(
        flat,
        np.array([[1, 2, 3, 4, 9], [5, 6, 7, 8, 10]], dtype=np.float64),
    )
    restored = view.read(flat, by="path")
    np.testing.assert_array_equal(
        restored[matrix.path], np.array([[[1, 2], [3, 4]], [[5, 6], [7, 8]]])
    )


def test_shared_inputs_and_parameters_broadcast_but_states_require_rows() -> None:
    scalar = _info("scalar", "Root::scalar", 0, 1, (1,))
    for kind in ("u", "p"):
        view = BatchVariableView(infos=(scalar,), total_size=1, batch_size=3, kind=kind)
        np.testing.assert_array_equal(
            view.build({scalar.path: np.array([1.0])}),
            np.array([[1.0], [1.0], [1.0]]),
        )

    for kind in ("x", "xd"):
        view = BatchVariableView(infos=(scalar,), total_size=1, batch_size=3, kind=kind)
        with pytest.raises(ValueError, match=f"expected {kind} variable"):
            view.build({scalar.path: np.array([1.0])})

    empty = BatchVariableView(infos=(), total_size=0, batch_size=3, kind="y")
    assert empty.build().shape == (3, 0)
    assert empty.read(np.empty((3, 0))) == {}


def test_parameter_defaults_repeat_for_each_batch_row() -> None:
    parameter = _info("gain", "Root::gain", 0, 1, (1,))
    view = BatchVariableView(
        infos=(parameter,),
        total_size=1,
        batch_size=2,
        kind="p",
        _defaults=np.array([2.5]),
    )
    np.testing.assert_array_equal(view.default(), np.array([[2.5], [2.5]]))
    np.testing.assert_array_equal(view.build(), np.array([[2.5], [2.5]]))


def test_single_environment_batch_default_is_rank_two() -> None:
    parameter = _info("gain", "Root::gain", 0, 1, (1,))
    view = BatchVariableView(
        infos=(parameter,),
        total_size=1,
        batch_size=1,
        kind="p",
        _defaults=np.array([2.5]),
    )
    np.testing.assert_array_equal(view.default(), np.array([[2.5]]))
    assert view.default().shape == (1, 1)


def test_single_item_batch_retains_rank_two_boundary() -> None:
    variable = _info("state", "Root::state", 0, 2, (2,))
    view = BatchVariableView(infos=(variable,), total_size=2, batch_size=1, kind="x")
    value = np.array([[3.0, 4.0]])
    assert view.build({variable.path: value}).shape == (1, 2)
    assert view.read(value, by="path")[variable.path].shape == (1, 2)
    with pytest.raises(ValueError, match="expected flat x batch"):
        view.read(np.array([3.0, 4.0]), by="path")


def test_batch_size_four_uses_one_row_per_sample() -> None:
    variable = _info("input", "Root::input", 0, 1, (1,))
    view = BatchVariableView(infos=(variable,), total_size=1, batch_size=4, kind="u")
    values = np.array([[1.0], [2.0], [3.0], [4.0]])
    flat = view.build({variable.path: values})
    np.testing.assert_array_equal(flat, values)
    np.testing.assert_array_equal(view.read(flat, by="path")[variable.path], values)


def test_native_and_batch_time_accept_shared_zero_dimensional_scalars() -> None:
    for value in (0.5, np.asarray(0.5)):
        np.testing.assert_array_equal(_shared_time_buffer(value), np.array([0.5]))
        assert _shared_time_scalar(value) is None
    with pytest.raises(ValueError, match="shared scalar"):
        _shared_time_buffer(np.array([0.5]))
    with pytest.raises(ValueError, match="shared scalar"):
        _shared_time_scalar(np.array([0.5, 1.0]))


def test_native_batch_size_one_preserves_rank_two_outputs() -> None:
    output = _normalize_native_output(np.array([[2.0, 3.0]]), 2, 1, "y")
    np.testing.assert_array_equal(output, np.array([[2.0, 3.0]]))
    assert output.shape == (1, 2)
    with pytest.raises(ValueError, match="expected native y"):
        _normalize_native_output(np.array([2.0, 3.0]), 2, 1, "y")
