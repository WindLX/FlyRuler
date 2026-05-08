from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

import numpy as np
import polars as pl
from fly_ruler_core.compiler import CompiledModel


class Recorder:
    """
    Flexible data recorder for FlyRuler simulations.

    The recorder stores simulation data in (batch, step, data) format,
    supporting flexible recording strategies:
    - Record at each simulation step
    - Record after simulation completes
    - Record in chunks during simulation

    Users pass flat vectors (Symbol or numpy arrays), and the recorder
    automatically converts them to numpy and uses the CompiledModel's API
    to construct semantically rich column names.

    Example:
        recorder = Recorder(model, output_dir="./results")

        # Option 1: Record step by step (pass Symbol directly)
        for i in range(steps):
            t = i * dt
            x, xd, y, mon = step_fn(t, x, xd, u, p)
            # No need to convert - recorder handles it automatically
            recorder.record(step=i, time=t, x=x, y=y, u=u)
        recorder.save()

        # Option 2: Record batch data at once
        # data shape: (batch, steps, dim)
        recorder.record_batch(times=times, x=x_batch, xd=xd_batch, ...)
        recorder.save()
    """

    def __init__(
        self,
        model: CompiledModel,
        output_dir: Path | str = "./results",
    ):
        """
        Initialize the recorder.

        Args:
            model: CompiledModel instance used to interpret flat vectors
            output_dir: Directory to save results
        """
        self.model = model
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Data storage: separate arrays for each variable type
        # Shape: (num_records, dim)
        self._batch_indices: list[int] = []
        self._step_indices: list[int] = []
        self._times: list[float] = []
        self._x_data: list[np.ndarray] = []
        self._xd_data: list[np.ndarray] = []
        self._y_data: list[np.ndarray] = []
        self._u_data: list[np.ndarray] = []
        self._p_data: list[np.ndarray] = []
        self._monitor_data: list[np.ndarray] = []

        # Cache column names (computed once)
        self._column_names: dict[str, list[str]] = {}

        # Metadata
        self._metadata: dict[str, Any] = {
            "backend": model.backend.__name__,
            "dt": model.dt,
            "timestamp": datetime.now().isoformat(),
            "execution_order": [str(bid) for bid in model.execution_order],
            "block_map": {str(bid): str(blk) for bid, blk in model.block_map.items()},
        }

    def record(
        self,
        step: int,
        time: float,
        x: Any = None,
        xd: Any = None,
        y: Any = None,
        u: Any = None,
        p: Any = None,
        monitor: Any = None,
        batch_idx: int = 0,
    ):
        """
        Record a single time step of simulation data.

        Args:
            step: Step index
            time: Simulation time
            x: Flat continuous state (Symbol or numpy array)
            xd: Flat discrete state (Symbol or numpy array)
            y: Flat output (Symbol or numpy array)
            u: Flat input (Symbol or numpy array)
            p: Flat parameter (Symbol or numpy array)
            monitor: Flat monitor (Symbol or numpy array)
            batch_idx: Batch index for this data point (default 0)
        """
        self._batch_indices.append(batch_idx)
        self._step_indices.append(step)
        self._times.append(time)

        # Store raw arrays (will be interpreted during save())
        # Use backend.asarray to convert Symbol to numpy, or np.asarray for numpy arrays
        if x is not None:
            x_np = self.model.backend.asarray(x)
            self._x_data.append(np.atleast_1d(x_np).flatten())
        if xd is not None:
            xd_np = self.model.backend.asarray(xd)
            self._xd_data.append(np.atleast_1d(xd_np).flatten())
        if y is not None:
            y_np = self.model.backend.asarray(y)
            self._y_data.append(np.atleast_1d(y_np).flatten())
        if u is not None:
            u_np = self.model.backend.asarray(u)
            self._u_data.append(np.atleast_1d(u_np).flatten())
        if p is not None:
            p_np = self.model.backend.asarray(p)
            self._p_data.append(np.atleast_1d(p_np).flatten())
        if monitor is not None:
            mon_np = self.model.backend.asarray(monitor)
            self._monitor_data.append(np.atleast_1d(mon_np).flatten())

    def record_batch(
        self,
        times: np.ndarray,
        x: np.ndarray | None = None,
        xd: np.ndarray | None = None,
        y: np.ndarray | None = None,
        u: np.ndarray | None = None,
        p: np.ndarray | None = None,
        monitor: np.ndarray | None = None,
    ):
        """
        Record batch simulation data with shape (batch, steps, data).
        This method is optimized for bulk data insertion.

        Args:
            times: Time array with shape (steps,) or (batch, steps)
            x: Continuous state array with shape (batch, steps, xdim)
            xd: Discrete state array with shape (batch, steps, xddim)
            y: Output array with shape (batch, steps, ydim)
            u: Input array with shape (batch, steps, udim)
            p: Parameter array with shape (batch, steps, pdim) or (batch, pdim)
            monitor: Monitor array with shape (batch, steps, mondim)
        """
        # Determine batch size and steps
        if x is not None:
            batch_size, steps = x.shape[:2]
        elif xd is not None:
            batch_size, steps = xd.shape[:2]
        elif y is not None:
            batch_size, steps = y.shape[:2]
        elif u is not None:
            batch_size, steps = u.shape[:2]
        elif monitor is not None:
            batch_size, steps = monitor.shape[:2]
        else:
            raise ValueError("At least one data array must be provided")

        # Handle times array
        if times.ndim == 1:
            times = np.tile(times, (batch_size, 1))

        # Create batch and step indices
        batch_indices = np.repeat(np.arange(batch_size), steps)
        step_indices = np.tile(np.arange(steps), batch_size)
        times_flat = times.flatten()

        # Extend metadata lists
        self._batch_indices.extend(batch_indices.tolist())
        self._step_indices.extend(step_indices.tolist())
        self._times.extend(times_flat.tolist())

        # Reshape and store data: (batch, steps, dim) -> (batch*steps, dim)
        if x is not None:
            x_reshaped = x.reshape(batch_size * steps, -1)
            self._x_data.extend([row for row in x_reshaped])

        if xd is not None:
            xd_reshaped = xd.reshape(batch_size * steps, -1)
            self._xd_data.extend([row for row in xd_reshaped])

        if y is not None:
            y_reshaped = y.reshape(batch_size * steps, -1)
            self._y_data.extend([row for row in y_reshaped])

        if u is not None:
            u_reshaped = u.reshape(batch_size * steps, -1)
            self._u_data.extend([row for row in u_reshaped])

        if p is not None:
            if p.ndim == 3:  # (batch, steps, pdim)
                p_reshaped = p.reshape(batch_size * steps, -1)
            else:  # (batch, pdim) - repeat for each step
                p_reshaped = np.repeat(p, steps, axis=0)
            self._p_data.extend([row for row in p_reshaped])

        if monitor is not None:
            mon_reshaped = monitor.reshape(batch_size * steps, -1)
            self._monitor_data.extend([row for row in mon_reshaped])

    def clear(self):
        """Clear all recorded data."""
        self._batch_indices.clear()
        self._step_indices.clear()
        self._times.clear()
        self._x_data.clear()
        self._xd_data.clear()
        self._y_data.clear()
        self._u_data.clear()
        self._p_data.clear()
        self._monitor_data.clear()

    def _get_column_names(self, var_type: str) -> list[str]:
        """Get column names for a variable type (cached).

        Supports scalar, vector, and matrix shapes.
        """
        if var_type in self._column_names:
            return self._column_names[var_type]

        column_names: list[str] = []

        # Use the model's plan to get key names and shapes directly
        if var_type == "x":
            plan = self.model.execution_plan.continuous_states_plan
        elif var_type == "xd":
            plan = self.model.execution_plan.discrete_states_plan
        elif var_type == "y":
            plan = self.model.execution_plan.outputs_plan
        elif var_type == "u":
            plan = self.model.execution_plan.inputs_plan
        elif var_type == "p":
            plan = self.model.execution_plan.parameters_plan
        elif var_type == "monitor":
            # Monitor uses probe_layout which has a different structure:
            # (path, start, size, shape)
            for path, _start, _size, shape in self.model.probe_layout:
                self._expand_name_by_shape(column_names, path, shape)
            self._column_names[var_type] = column_names
            return column_names
        else:
            return []

        # For x, xd, y, u, p: iterate through the plan
        # Plan format: (start, size, shape, key)
        for _start, _size, shape, key in plan:
            self._expand_name_by_shape(column_names, key, shape)

        self._column_names[var_type] = column_names
        return column_names

    @staticmethod
    def _expand_name_by_shape(
        column_names: list[str], key: str, shape: list[int]
    ) -> None:
        """Expand a variable name into column names based on its shape.

        Args:
            column_names: List to append column names to
            key: Variable name/path
            shape: Variable shape (empty/[1]=scalar, [n]=vector, [m,n]=matrix)
        """
        if len(shape) == 0 or (len(shape) == 1 and shape[0] == 1):
            # Scalar
            column_names.append(key)
        elif len(shape) == 1:
            # Vector
            for i in range(shape[0]):
                column_names.append(f"{key}[{i}]")
        elif len(shape) == 2:
            # Matrix
            for i in range(shape[0]):
                for j in range(shape[1]):
                    column_names.append(f"{key}[{i},{j}]")
        else:
            # Higher dimensional - flatten with linear index
            total = 1
            for dim in shape:
                total *= dim
            for i in range(total):
                column_names.append(f"{key}[{i}]")

    def save(self, filename: str = "simulation_data"):
        """
        Save recorded data to disk.

        Args:
            filename: Base filename (without extension) for output files
        """
        if not self._times:
            print("No data to save.")
            return

        print(f"Saving {len(self._times)} records to {self.output_dir}...")

        # Build DataFrame
        data_dict = {
            "batch": self._batch_indices,
            "step": self._step_indices,
            "time": self._times,
        }

        # Add variable data with semantically rich column names
        if self._x_data:
            x_array = np.array(self._x_data)
            x_cols = self._get_column_names("x")
            for i, col in enumerate(x_cols):
                data_dict[f"x:{col}"] = x_array[:, i] if i < x_array.shape[1] else []

        if self._xd_data:
            xd_array = np.array(self._xd_data)
            xd_cols = self._get_column_names("xd")
            for i, col in enumerate(xd_cols):
                data_dict[f"xd:{col}"] = xd_array[:, i] if i < xd_array.shape[1] else []

        if self._y_data:
            y_array = np.array(self._y_data)
            y_cols = self._get_column_names("y")
            for i, col in enumerate(y_cols):
                data_dict[f"y:{col}"] = y_array[:, i] if i < y_array.shape[1] else []

        if self._u_data:
            u_array = np.array(self._u_data)
            u_cols = self._get_column_names("u")
            for i, col in enumerate(u_cols):
                data_dict[f"u:{col}"] = u_array[:, i] if i < u_array.shape[1] else []

        if self._p_data:
            p_array = np.array(self._p_data)
            p_cols = self._get_column_names("p")
            for i, col in enumerate(p_cols):
                data_dict[f"p:{col}"] = p_array[:, i] if i < p_array.shape[1] else []

        if self._monitor_data:
            mon_array = np.array(self._monitor_data)
            mon_cols = self._get_column_names("monitor")
            for i, col in enumerate(mon_cols):
                data_dict[f"monitor:{col}"] = (
                    mon_array[:, i] if i < mon_array.shape[1] else []
                )

        df = pl.DataFrame(data_dict)

        # Save Parquet
        parquet_path = self.output_dir / f"{filename}.parquet"
        df.write_parquet(parquet_path)
        print(f"Data saved to {parquet_path}")

        # Update and save metadata
        self._metadata["total_records"] = len(self._times)
        self._metadata["save_timestamp"] = datetime.now().isoformat()
        self._metadata["columns"] = list(data_dict.keys())

        meta_path = self.output_dir / f"{filename}_metadata.json"
        with open(meta_path, "w") as f:
            json.dump(self._metadata, f, indent=2)
        print(f"Metadata saved to {meta_path}")

    def get_dataframe(self) -> pl.DataFrame:
        """
        Get current recorded data as a Polars DataFrame.

        Returns:
            DataFrame containing all recorded data
        """
        if not self._times:
            return pl.DataFrame()

        # Build DataFrame with same logic as save()
        data_dict = {
            "batch": self._batch_indices,
            "step": self._step_indices,
            "time": self._times,
        }

        if self._x_data:
            x_array = np.array(self._x_data)
            x_cols = self._get_column_names("x")
            for i, col in enumerate(x_cols):
                data_dict[f"x:{col}"] = x_array[:, i] if i < x_array.shape[1] else []

        if self._xd_data:
            xd_array = np.array(self._xd_data)
            xd_cols = self._get_column_names("xd")
            for i, col in enumerate(xd_cols):
                data_dict[f"xd:{col}"] = xd_array[:, i] if i < xd_array.shape[1] else []

        if self._y_data:
            y_array = np.array(self._y_data)
            y_cols = self._get_column_names("y")
            for i, col in enumerate(y_cols):
                data_dict[f"y:{col}"] = y_array[:, i] if i < y_array.shape[1] else []

        if self._u_data:
            u_array = np.array(self._u_data)
            u_cols = self._get_column_names("u")
            for i, col in enumerate(u_cols):
                data_dict[f"u:{col}"] = u_array[:, i] if i < u_array.shape[1] else []

        if self._p_data:
            p_array = np.array(self._p_data)
            p_cols = self._get_column_names("p")
            for i, col in enumerate(p_cols):
                data_dict[f"p:{col}"] = p_array[:, i] if i < p_array.shape[1] else []

        if self._monitor_data:
            mon_array = np.array(self._monitor_data)
            mon_cols = self._get_column_names("monitor")
            for i, col in enumerate(mon_cols):
                data_dict[f"monitor:{col}"] = (
                    mon_array[:, i] if i < mon_array.shape[1] else []
                )

        return pl.DataFrame(data_dict)
