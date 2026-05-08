"""
Unit tests for runtime Recorder module.
"""

import json
import tempfile
from pathlib import Path
from unittest.mock import MagicMock

import numpy as np
import pytest

from fly_ruler_std.runtime.recorder import Recorder


def create_mock_model(
    backend_name="TestBackend",
    continuous_states_plan=None,
    discrete_states_plan=None,
    outputs_plan=None,
    inputs_plan=None,
    parameters_plan=None,
    probe_layout=None,
):
    """Create a mock CompiledModel for testing."""
    mock_model = MagicMock()

    # Create mock backend with __name__ attribute
    mock_backend = MagicMock()
    mock_backend.__name__ = backend_name
    mock_backend.asarray = lambda x: np.asarray(x)
    mock_model.backend = mock_backend

    mock_model.dt = 0.1
    mock_model.execution_order = [0, 1, 2]
    mock_model.block_map = {0: "block1", 1: "block2", 2: "block3"}

    # Mock execution plan
    mock_plan = MagicMock()
    mock_plan.continuous_states_plan = continuous_states_plan or []
    mock_plan.discrete_states_plan = discrete_states_plan or []
    mock_plan.outputs_plan = outputs_plan or []
    mock_plan.inputs_plan = inputs_plan or []
    mock_plan.parameters_plan = parameters_plan or []
    mock_model.execution_plan = mock_plan

    # Mock probe layout
    mock_model.probe_layout = probe_layout or []

    return mock_model


class TestRecorderInitialization:
    """Tests for Recorder initialization."""

    def test_init_with_string_output_dir(self):
        """Test initializing recorder with string output directory."""
        mock_model = create_mock_model()

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)
            assert recorder.output_dir == Path(tmpdir)
            assert recorder.output_dir.exists()

    def test_init_with_path_output_dir(self):
        """Test initializing recorder with Path output directory."""
        mock_model = create_mock_model()

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=Path(tmpdir))
            assert recorder.output_dir == Path(tmpdir)
            assert recorder.output_dir.exists()

    def test_init_creates_output_directory(self):
        """Test that recorder creates output directory if it doesn't exist."""
        mock_model = create_mock_model()

        with tempfile.TemporaryDirectory() as tmpdir:
            new_dir = Path(tmpdir) / "new" / "nested" / "dir"
            recorder = Recorder(mock_model, output_dir=new_dir)
            assert new_dir.exists()


class TestRecorderClear:
    """Tests for Recorder.clear() method."""

    def test_clear_all_data(self):
        """Test clearing all recorded data."""
        mock_model = create_mock_model()

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)

            # Record some data
            recorder.record(step=0, time=0.0, x=np.array([1.0, 2.0]))
            recorder.record(step=1, time=0.1, x=np.array([3.0, 4.0]))

            # Verify data was recorded
            assert len(recorder._times) == 2
            assert len(recorder._x_data) == 2

            # Clear data
            recorder.clear()

            # Verify data was cleared
            assert len(recorder._times) == 0
            assert len(recorder._x_data) == 0
            assert len(recorder._step_indices) == 0
            assert len(recorder._batch_indices) == 0


class TestRecorderRecord:
    """Tests for Recorder.record() method."""

    def test_record_single_step(self):
        """Test recording a single time step."""
        mock_model = create_mock_model()

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)
            recorder.record(step=0, time=0.0)

            assert len(recorder._times) == 1
            assert recorder._times[0] == 0.0
            assert recorder._step_indices[0] == 0
            assert recorder._batch_indices[0] == 0

    def test_record_with_continuous_state(self):
        """Test recording with continuous state."""
        mock_model = create_mock_model(
            continuous_states_plan=[(0, 2, [2], "x")]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)
            recorder.record(step=0, time=0.0, x=np.array([1.0, 2.0]))

            assert len(recorder._x_data) == 1
            np.testing.assert_array_almost_equal(recorder._x_data[0], [1.0, 2.0])

    def test_record_with_multiple_variables(self):
        """Test recording with multiple variable types."""
        mock_model = create_mock_model(
            continuous_states_plan=[(0, 2, [2], "x")],
            discrete_states_plan=[(0, 1, [1], "xd")],
            outputs_plan=[(0, 1, [1], "y")],
            inputs_plan=[(0, 1, [1], "u")],
            parameters_plan=[(0, 2, [2], "p")],
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)
            recorder.record(
                step=0,
                time=0.0,
                x=np.array([1.0, 2.0]),
                xd=np.array([0.0]),
                y=np.array([0.5]),
                u=np.array([1.0]),
                p=np.array([1.0, 2.0]),
            )

            assert len(recorder._x_data) == 1
            assert len(recorder._xd_data) == 1
            assert len(recorder._y_data) == 1
            assert len(recorder._u_data) == 1
            assert len(recorder._p_data) == 1

    def test_record_with_batch_index(self):
        """Test recording with custom batch index."""
        mock_model = create_mock_model()

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)
            recorder.record(step=0, time=0.0, batch_idx=5)

            assert recorder._batch_indices[0] == 5

    def test_record_with_scalar_input(self):
        """Test recording scalar input is converted to 1D array."""
        mock_model = create_mock_model(
            inputs_plan=[(0, 1, [1], "u")]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)
            recorder.record(step=0, time=0.0, u=5.0)

            assert len(recorder._u_data) == 1
            assert recorder._u_data[0].shape == (1,)


class TestRecorderRecordBatch:
    """Tests for Recorder.record_batch() method."""

    def test_record_batch_with_times_array(self):
        """Test recording batch data with time array."""
        mock_model = create_mock_model(
            continuous_states_plan=[(0, 2, [2], "x")]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)

            times = np.arange(10) * 0.1
            x_data = np.random.rand(1, 10, 2)  # (batch, steps, xdim)

            recorder.record_batch(times=times, x=x_data)

            assert len(recorder._times) == 10
            assert len(recorder._x_data) == 10
            assert recorder._batch_indices == [0] * 10
            assert recorder._step_indices == list(range(10))

    def test_record_batch_with_multiple_batches(self):
        """Test recording batch data with multiple batches."""
        mock_model = create_mock_model(
            continuous_states_plan=[(0, 2, [2], "x")]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)

            batch_size = 3
            steps = 5
            times = np.arange(steps) * 0.1
            x_data = np.random.rand(batch_size, steps, 2)

            recorder.record_batch(times=times, x=x_data)

            expected_records = batch_size * steps
            assert len(recorder._times) == expected_records
            assert len(recorder._x_data) == expected_records
            # Check batch indices: [0,0,0,0,0, 1,1,1,1,1, 2,2,2,2,2]
            expected_batch = [0] * steps + [1] * steps + [2] * steps
            assert recorder._batch_indices == expected_batch
            # Check step indices: [0,1,2,3,4, 0,1,2,3,4, 0,1,2,3,4]
            expected_steps = list(range(steps)) * batch_size
            assert recorder._step_indices == expected_steps

    def test_record_batch_with_1d_times(self):
        """Test that 1D times array is tiled for multiple batches."""
        mock_model = create_mock_model(
            continuous_states_plan=[(0, 1, [1], "x")]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)

            batch_size = 2
            steps = 3
            times_1d = np.array([0.0, 0.1, 0.2])
            x_data = np.random.rand(batch_size, steps, 1)

            recorder.record_batch(times=times_1d, x=x_data)

            # All records should have times
            assert len(recorder._times) == batch_size * steps

    def test_record_batch_raises_without_data(self):
        """Test that record_batch raises if no data arrays provided."""
        mock_model = create_mock_model()

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)

            with pytest.raises(ValueError, match="At least one data array"):
                recorder.record_batch(times=np.array([0.0, 0.1]))


class TestRecorderColumnNames:
    """Tests for Recorder column name generation."""

    def test_expand_scalar_name(self):
        """Test expanding scalar variable to column name."""
        mock_model = create_mock_model(
            continuous_states_plan=[(0, 1, [1], "scalar_var")]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)
            cols = recorder._get_column_names("x")

            assert cols == ["scalar_var"]

    def test_expand_vector_name(self):
        """Test expanding vector variable to column names."""
        mock_model = create_mock_model(
            continuous_states_plan=[(0, 3, [3], "vector_var")]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)
            cols = recorder._get_column_names("x")

            assert cols == ["vector_var[0]", "vector_var[1]", "vector_var[2]"]

    def test_expand_matrix_name(self):
        """Test expanding matrix variable to column names."""
        mock_model = create_mock_model(
            continuous_states_plan=[(0, 4, [2, 2], "matrix_var")]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)
            cols = recorder._get_column_names("x")

            assert cols == ["matrix_var[0,0]", "matrix_var[0,1]",
                           "matrix_var[1,0]", "matrix_var[1,1]"]

    def test_column_names_cached(self):
        """Test that column names are cached."""
        mock_model = create_mock_model(
            continuous_states_plan=[(0, 1, [1], "x")]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)

            # Call twice
            cols1 = recorder._get_column_names("x")
            cols2 = recorder._get_column_names("x")

            # Should be same object (cached)
            assert cols1 is cols2


class TestRecorderGetDataFrame:
    """Tests for Recorder.get_dataframe() method."""

    def test_get_dataframe_empty(self):
        """Test getting DataFrame when no data recorded."""
        mock_model = create_mock_model()

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)
            df = recorder.get_dataframe()

            assert len(df) == 0

    def test_get_dataframe_with_data(self):
        """Test getting DataFrame with recorded data."""
        mock_model = create_mock_model(
            continuous_states_plan=[(0, 2, [2], "x")],
            discrete_states_plan=[(0, 2, [2], "xd")],  # Use 2-element vector
            outputs_plan=[(0, 1, [1], "y")],
            inputs_plan=[(0, 1, [1], "u")],
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)

            # Record some data
            recorder.record(step=0, time=0.0, x=np.array([1.0, 2.0]), xd=np.array([0.0, 0.1]))
            recorder.record(step=1, time=0.1, x=np.array([3.0, 4.0]), xd=np.array([1.0, 1.1]))

            df = recorder.get_dataframe()

            assert len(df) == 2
            assert "batch" in df.columns
            assert "step" in df.columns
            assert "time" in df.columns
            assert "x:x[0]" in df.columns
            assert "x:x[1]" in df.columns
            assert "xd:xd[0]" in df.columns
            assert "xd:xd[1]" in df.columns

    def test_get_dataframe_has_correct_values(self):
        """Test that DataFrame contains correct values."""
        mock_model = create_mock_model(
            continuous_states_plan=[(0, 1, [1], "scalar")]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)

            recorder.record(step=0, time=1.5, x=np.array([42.0]))

            df = recorder.get_dataframe()

            assert df["time"][0] == 1.5
            assert df["x:scalar"][0] == 42.0


class TestRecorderSave:
    """Tests for Recorder.save() method."""

    def test_save_no_data(self):
        """Test saving with no data shows message."""
        mock_model = create_mock_model()

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)
            # Should not raise, just print message
            recorder.save()

    def test_save_creates_parquet_file(self):
        """Test that save creates parquet file."""
        mock_model = create_mock_model(
            continuous_states_plan=[(0, 1, [1], "x")]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)
            recorder.record(step=0, time=0.0, x=np.array([1.0]))
            recorder.save(filename="test_data")

            parquet_path = Path(tmpdir) / "test_data.parquet"
            assert parquet_path.exists()

    def test_save_creates_metadata_file(self):
        """Test that save creates metadata JSON file."""
        mock_model = create_mock_model(
            continuous_states_plan=[(0, 1, [1], "x")]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)
            recorder.record(step=0, time=0.0, x=np.array([1.0]))
            recorder.save(filename="test_data")

            meta_path = Path(tmpdir) / "test_data_metadata.json"
            assert meta_path.exists()

            with open(meta_path) as f:
                metadata = json.load(f)

            assert "backend" in metadata
            assert "dt" in metadata
            assert "total_records" in metadata
            assert metadata["total_records"] == 1

    def test_save_with_multiple_records(self):
        """Test saving multiple records."""
        mock_model = create_mock_model(
            continuous_states_plan=[(0, 1, [1], "x")]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)

            for i in range(10):
                recorder.record(step=i, time=i * 0.1, x=np.array([float(i)]))

            recorder.save(filename="multi_data")

            parquet_path = Path(tmpdir) / "multi_data.parquet"
            assert parquet_path.exists()

            # Read and verify
            import polars as pl
            df = pl.read_parquet(parquet_path)
            assert len(df) == 10


class TestRecorderMonitorData:
    """Tests for recording monitor/probe data."""

    def test_record_monitor_data(self):
        """Test recording monitor data."""
        mock_model = create_mock_model(
            probe_layout=[
                ("monitor1", 0, 1, [1]),
                ("monitor2", 1, 2, [2]),
            ]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)
            recorder.record(step=0, time=0.0, monitor=np.array([1.0, 2.0, 3.0]))

            assert len(recorder._monitor_data) == 1
            np.testing.assert_array_almost_equal(
                recorder._monitor_data[0], [1.0, 2.0, 3.0]
            )

    def test_get_dataframe_with_monitor(self):
        """Test getting DataFrame with monitor data."""
        mock_model = create_mock_model(
            probe_layout=[("probe1", 0, 1, [1])]
        )

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)
            recorder.record(step=0, time=0.0, monitor=np.array([5.0]))

            df = recorder.get_dataframe()

            assert "monitor:probe1" in df.columns


class TestRecorderMetadata:
    """Tests for Recorder metadata handling."""

    def test_metadata_contains_backend(self):
        """Test that metadata contains backend info."""
        mock_model = create_mock_model(backend_name="TestBackend")

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)

            assert recorder._metadata["backend"] == "TestBackend"
            assert recorder._metadata["dt"] == 0.1

    def test_metadata_contains_execution_order(self):
        """Test that metadata contains execution order."""
        mock_model = create_mock_model()

        with tempfile.TemporaryDirectory() as tmpdir:
            recorder = Recorder(mock_model, output_dir=tmpdir)

            assert recorder._metadata["execution_order"] == ["0", "1", "2"]
            assert recorder._metadata["block_map"]["0"] == "block1"
