"""
Unit tests for runtime Loader module.
"""

import json
import tempfile
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import numpy as np
import polars as pl
import pytest

from fly_ruler_std.runtime.record import Loader


def create_mock_model(
    continuous_states_plan=None,
    discrete_states_plan=None,
    outputs_plan=None,
    inputs_plan=None,
    parameters_plan=None,
    probe_layout=None,
):
    """Create a mock CompiledModel for Loader testing."""
    mock_model = MagicMock()

    mock_backend = MagicMock()
    mock_backend.__name__ = "TestBackend"
    mock_backend.asarray = lambda x: np.asarray(x)
    mock_model.backend = mock_backend
    mock_model.dt = 0.1

    mock_plan = MagicMock()
    mock_plan.continuous_states_plan = continuous_states_plan or []
    mock_plan.discrete_states_plan = discrete_states_plan or []
    mock_plan.outputs_plan = outputs_plan or []
    mock_plan.inputs_plan = inputs_plan or []
    mock_plan.parameters_plan = parameters_plan or []
    mock_model.execution_plan = mock_plan

    mock_model.probe_layout = probe_layout or []

    return mock_model


def _make_parquet_and_meta(
    tmpdir: Path,
    columns: list[str],
    data: list[list],
    metadata: dict | None = None,
    filename: str = "simulation_data",
):
    """Helper: create parquet + metadata files in tmpdir.

    data is row-major: each inner list is one row.
    """
    # Build DataFrame
    col_data: list[Any] = (
        list(zip(*data, strict=False)) if data else [[] for _ in columns]
    )
    df = pl.DataFrame(dict(zip(columns, col_data, strict=False)))
    df.write_parquet(tmpdir / f"{filename}.parquet")

    if metadata is None:
        metadata = {
            "timestamp": "2025-01-01T00:00:00",
            "total_records": len(data),
            "columns": columns,
            "save_timestamp": "2025-01-01T00:00:01",
        }
    with open(tmpdir / f"{filename}_metadata.json", "w") as f:
        json.dump(metadata, f)


# ------------------------------------------------------------------
# _parse_column_name tests
# ------------------------------------------------------------------


class TestParseColumnName:
    def test_scalar(self):
        assert Loader._parse_column_name("y:Root::output_y") == (
            "y",
            "Root::output_y",
            None,
        )

    def test_vector(self):
        assert Loader._parse_column_name("x:Root.ss::x[0]") == ("x", "Root.ss::x", (0,))

    def test_matrix(self):
        assert Loader._parse_column_name("p:Root.ss::A[1,0]") == (
            "p",
            "Root.ss::A",
            (1, 0),
        )

    def test_monitor(self):
        assert Loader._parse_column_name("monitor:Root.b::probe[3]") == (
            "monitor",
            "Root.b::probe",
            (3,),
        )

    def test_invalid_raises(self):
        with pytest.raises(ValueError, match="Cannot parse"):
            Loader._parse_column_name("no_colon_here")


# ------------------------------------------------------------------
# Loader with model (model is required)
# ------------------------------------------------------------------


class TestLoaderWithModel:
    @pytest.fixture
    def loader_with_empty_model(self):
        """Loader with an empty model (no signals)."""
        model = create_mock_model()
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            _make_parquet_and_meta(
                base,
                columns=["batch", "step", "time"],
                data=[[0, 0, 0.0]],
            )
            yield Loader(base, model=model)

    @pytest.fixture
    def loader_with_signals(self):
        """Loader with model having x(2D vector), y(scalar), u(scalar), monitor(3D)."""
        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            _make_parquet_and_meta(
                base,
                columns=["batch", "step", "time", "x:Root.ss::x[0]", "x:Root.ss::x[1]"],
                data=[
                    [0, 0, 0.0, 1.0, 2.0],
                    [0, 1, 0.1, 3.0, 4.0],
                ],
            )
            x_plan = [(0, 2, [2], "Root.ss::x")]
            model = create_mock_model(continuous_states_plan=x_plan)
            yield Loader(base, model=model)

    @pytest.fixture
    def loader_with_all_vars(self):
        """Loader with model having x, y, u, monitor signals."""
        x_plan = [(0, 2, [2], "Root.ss::x")]
        y_plan = [(0, 1, [1], "Root::output_y")]
        u_plan = [(0, 1, [1], "Root::input_u")]
        probe_layout = [("Root.ss::probe", 0, 3, [3])]

        model = create_mock_model(
            continuous_states_plan=x_plan,
            outputs_plan=y_plan,
            inputs_plan=u_plan,
            probe_layout=probe_layout,
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            _make_parquet_and_meta(
                base,
                columns=[
                    "batch",
                    "step",
                    "time",
                    "x:Root.ss::x[0]",
                    "x:Root.ss::x[1]",
                    "y:Root::output_y",
                    "u:Root::input_u",
                    "monitor:Root.ss::probe[0]",
                    "monitor:Root.ss::probe[1]",
                    "monitor:Root.ss::probe[2]",
                ],
                data=[
                    [0, 0, 0.0, 1.0, 2.0, 10.0, 5.0, 100.0, 200.0, 300.0],
                    [0, 1, 0.1, 3.0, 4.0, 20.0, 6.0, 110.0, 210.0, 310.0],
                    [0, 2, 0.2, 5.0, 6.0, 30.0, 7.0, 120.0, 220.0, 320.0],
                ],
            )
            yield Loader(base, model=model)

    @pytest.fixture
    def loader_with_batches(self):
        """Loader with 2 batches, each having x(2D vector)."""
        x_plan = [(0, 2, [2], "Root.ss::x")]
        model = create_mock_model(continuous_states_plan=x_plan)

        with tempfile.TemporaryDirectory() as tmpdir:
            base = Path(tmpdir)
            _make_parquet_and_meta(
                base,
                columns=[
                    "batch",
                    "step",
                    "time",
                    "x:Root.ss::x[0]",
                    "x:Root.ss::x[1]",
                ],
                data=[
                    [0, 0, 0.0, 1.0, 2.0],
                    [0, 1, 0.1, 3.0, 4.0],
                    [1, 0, 0.0, 5.0, 6.0],
                    [1, 1, 0.1, 7.0, 8.0],
                ],
            )
            yield Loader(base, model=model)

    # --- Meta properties ---

    def test_meta_properties(self, loader_with_signals):
        """Verify meta properties on basic data."""
        loader = loader_with_signals
        assert loader.total_records == 2
        assert "Root.ss::x" in str(loader.columns)
        assert loader.time_range == (0.0, 0.1)
        assert loader.batches == [0]
        assert loader.metadata is not None
        assert loader.model is not None

    def test_dataframe_property(self, loader_with_empty_model):
        """Raw DataFrame is accessible."""
        assert isinstance(loader_with_empty_model.dataframe, pl.DataFrame)
        assert len(loader_with_empty_model.dataframe) == 1

    def test_timestamp_properties(self, loader_with_signals):
        assert loader_with_signals.timestamp == "2025-01-01T00:00:00"
        assert loader_with_signals.save_timestamp == "2025-01-01T00:00:01"

    def test_compiled_model_info(self, loader_with_signals):
        assert isinstance(loader_with_signals.compiled_model_info, dict)

    # --- get_x ---

    def test_get_x_with_path(self, loader_with_all_vars):
        """get_x with path returns (n, dim) array."""
        arr = loader_with_all_vars.get_x("Root.ss::x")
        assert arr.shape == (3, 2)

    def test_get_x_with_index(self, loader_with_all_vars):
        """Index into the last dimension of a vector signal."""
        arr = loader_with_all_vars.get_x("Root.ss::x", index=0)
        assert arr.shape == (3,)
        np.testing.assert_array_equal(arr, [1.0, 3.0, 5.0])

    def test_get_x_without_path(self, loader_with_signals):
        """Without path returns all x columns."""
        arr = loader_with_signals.get_x()
        assert arr.shape == (2, 2)
        np.testing.assert_array_equal(arr, [[1.0, 2.0], [3.0, 4.0]])

    # --- get_y ---

    def test_get_y_scalar(self, loader_with_all_vars):
        """Scalar output returns shape (n, 1)."""
        arr = loader_with_all_vars.get_y("Root::output_y")
        assert arr.shape == (3, 1)
        np.testing.assert_array_equal(arr.flatten(), [10.0, 20.0, 30.0])

    def test_get_y_scalar_ignores_index(self, loader_with_all_vars):
        """Index on a scalar signal returns same (n, 1) array."""
        arr = loader_with_all_vars.get_y("Root::output_y", index=0)
        assert arr.shape == (3, 1)

    def test_get_y_without_path(self, loader_with_all_vars):
        """Without path returns all y columns."""
        arr = loader_with_all_vars.get_y()
        assert arr.shape == (3, 1)

    # --- get_u ---

    def test_get_u(self, loader_with_all_vars):
        arr = loader_with_all_vars.get_u("Root::input_u")
        assert arr.shape == (3, 1)

    # --- get_monitor ---

    def test_get_monitor(self, loader_with_all_vars):
        arr = loader_with_all_vars.get_monitor("Root.ss::probe")
        assert arr.shape == (3, 3)

    def test_get_monitor_with_index(self, loader_with_all_vars):
        arr = loader_with_all_vars.get_monitor("Root.ss::probe", index=1)
        assert arr.shape == (3,)
        np.testing.assert_array_equal(arr, [200.0, 210.0, 220.0])

    # --- timerange ---

    def test_time_range_filter(self, loader_with_all_vars):
        """time_range filters rows correctly."""
        arr = loader_with_all_vars.get_x("Root.ss::x", time_range=(0.0, 0.1))
        assert arr.shape == (2, 2)
        np.testing.assert_array_equal(arr, [[1.0, 2.0], [3.0, 4.0]])

    # --- error cases ---

    def test_nonexistent_path(self, loader_with_all_vars):
        """Asking for a path that doesn't exist raises KeyError."""
        with pytest.raises(KeyError, match="No data for x:'bad.path'"):
            loader_with_all_vars.get_x("bad.path")

    def test_index_out_of_range(self, loader_with_all_vars):
        """Index beyond bounds raises IndexError."""
        with pytest.raises(IndexError, match="Index 5 out of range"):
            loader_with_all_vars.get_x("Root.ss::x", index=5)

    # --- empty var types ---

    def test_empty_xd(self, loader_with_all_vars):
        """get_xd on a model with no discrete states returns empty."""
        arr = loader_with_all_vars.get_xd()
        assert arr.shape == (3, 0)

    def test_empty_p(self, loader_with_all_vars):
        """get_p without path on model with no params returns empty."""
        arr = loader_with_all_vars.get_p()
        assert arr.shape == (3, 0)

    # --- batch_id filtering ---

    def test_get_x_with_batch_id(self, loader_with_batches):
        """Filter by batch_id returns only that batch's data."""
        arr = loader_with_batches.get_x("Root.ss::x", batch_id=0)
        assert arr.shape == (2, 2)
        np.testing.assert_array_equal(arr, [[1.0, 2.0], [3.0, 4.0]])

    def test_get_x_batch_1(self, loader_with_batches):
        arr = loader_with_batches.get_x("Root.ss::x", batch_id=1)
        assert arr.shape == (2, 2)
        np.testing.assert_array_equal(arr, [[5.0, 6.0], [7.0, 8.0]])

    def test_batch_id_no_path(self, loader_with_batches):
        """batch_id works without path."""
        arr = loader_with_batches.get_x(batch_id=1)
        assert arr.shape == (2, 2)
        np.testing.assert_array_equal(arr, [[5.0, 6.0], [7.0, 8.0]])

    def test_batches_property(self, loader_with_batches):
        assert loader_with_batches.batches == [0, 1]

    # --- get_dataframe ---

    def test_get_dataframe_all(self, loader_with_batches):
        """get_dataframe() returns full DataFrame."""
        df = loader_with_batches.get_dataframe()
        assert isinstance(df, pl.DataFrame)
        assert len(df) == 4
        assert df["batch"].to_list() == [0, 0, 1, 1]

    def test_get_dataframe_batch(self, loader_with_batches):
        """get_dataframe(batch_id=...) filters to one batch."""
        df = loader_with_batches.get_dataframe(batch_id=1)
        assert len(df) == 2
        assert df["batch"].unique().to_list() == [1]

    def test_get_dataframe_empty_model(self, loader_with_empty_model):
        """get_dataframe works on minimal data."""
        df = loader_with_empty_model.get_dataframe()
        assert len(df) == 1
        assert list(df.columns) == ["batch", "step", "time"]
