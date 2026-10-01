from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import numpy as np
import polars as pl
from fly_ruler_core import CompiledModel

from .types import JsonObject


@dataclass(frozen=True)
class _ColumnInfo:
    col_indices: list[int]
    shape: list[int]


class Loader:
    """
    Load simulation data saved by Recorder.

    Supports loading parquet + metadata, and when a CompiledModel is provided,
    offers path-based access to individual signals with optional index and
    timerange filtering.

    Example:
        loader = Loader("./results_step", model=compiled_model)
        x_data = loader.get_x("Root.ss::x")           # all steps, shape (N, 2)
        x0 = loader.get_x("Root.ss::x", index=0)       # first element only
        subset = loader.get_x(timerange=(0.0, 1.0))    # time-filtered
    """

    _COL_PATTERN = re.compile(r"^([^:]+):(.+?)(?:\[([^\[\]]*)\])?$")

    def __init__(
        self,
        data_dir: Path | str,
        filename: str = "simulation_data",
        *,
        model: CompiledModel,
    ):
        self._data_dir = Path(data_dir)
        self._model = model

        # Load metadata
        meta_path = self._data_dir / f"{filename}_metadata.json"
        with open(meta_path) as f:
            self._metadata = cast(JsonObject, json.load(f))

        # Load parquet
        parquet_path = self._data_dir / f"{filename}.parquet"
        self._df = pl.read_parquet(parquet_path)

        # Build column map if model available
        self._col_map: dict[tuple[str, str], _ColumnInfo] = {}
        self._path_aliases: dict[tuple[str, str], str] = {}
        self._build_column_map()

    # ------------------------------------------------------------------
    # Column parsing & mapping
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_column_name(col: str) -> tuple[str, str, tuple[int, ...] | None]:
        """Parse a column name like 'x:Root.ss::x[0]' into (var_type, path, index)."""
        m = Loader._COL_PATTERN.match(col)
        if m is None:
            raise ValueError(f"Cannot parse column name: {col!r}")
        var_type = m.group(1)
        path = m.group(2)
        index_str = m.group(3)
        if index_str is not None:
            # Flattened index: "0,1" for matrices, "0" for vectors
            index = tuple(int(i.strip()) for i in index_str.split(","))
        else:
            index = None
        return var_type, path, index

    def _build_column_map(self) -> None:
        """Map (var_type, path) -> {col_indices, shape} using the CompiledModel."""
        self._col_map.clear()

        # Build shape lookup from model plans
        shape_lookup: dict[tuple[str, str], list[int]] = {}

        plan = self._model.plan
        plan_map = {
            "x": plan.continuous_states_plan,
            "xd": plan.discrete_states_plan,
            "y": plan.outputs_plan,
            "u": plan.inputs_plan,
            "p": plan.parameters_plan,
        }

        for var_type, plan_obj in plan_map.items():
            if plan_obj is not None:
                for _, _, shape, key in plan_obj:
                    shape_lookup[(var_type, key)] = shape

        # effect uses effect_layout
        for path, _start, _size, shape in plan.effect_layout:
            shape_lookup[("effect", path)] = shape

        # Walk DataFrame columns and group by (var_type, path).
        # Skip metadata columns (batch, step, time) that don't match the pattern.
        groups: dict[tuple[str, str], list[int]] = {}
        for col_idx, col_name in enumerate(self._df.columns):
            m = Loader._COL_PATTERN.match(col_name)
            if m is None:
                continue
            vt = m.group(1)
            path = m.group(2)
            groups.setdefault((vt, path), []).append(col_idx)

        for (vt, recorded_name), col_indices in groups.items():
            path = recorded_name
            if (vt, path) not in shape_lookup:
                if vt == "x":
                    path = self._model.x.resolve(recorded_name)[0]
                elif vt == "xd":
                    path = self._model.xd.resolve(recorded_name)[0]
                elif vt == "y":
                    path = self._model.y.resolve(recorded_name)[0]
                elif vt == "u":
                    path = self._model.u.resolve(recorded_name)[0]
                elif vt == "p":
                    path = self._model.p.resolve(recorded_name)[0]
                elif vt == "effect":
                    path = self._model.effects.resolve(recorded_name)[0]
                self._path_aliases[(vt, recorded_name)] = path
            shape = shape_lookup.get(
                (vt, path),
                [
                    len(col_indices),
                ],
            )
            self._col_map[(vt, path)] = _ColumnInfo(
                col_indices=col_indices,
                shape=shape,
            )

    # ------------------------------------------------------------------
    # Core data access
    # ------------------------------------------------------------------

    def _get_data(
        self,
        var_type: str,
        path: str | None = None,
        index: int | None = None,
        time_range: tuple[float, float] | None = None,
        batch_id: int | None = None,
    ) -> np.ndarray:
        """
        Generic data retrieval.

        Args:
            var_type: One of 'x', 'xd', 'y', 'u', 'p', 'effect'
            path: Signal path string (requires model). If None, returns all
                  columns of this var_type.
            index: Optional index into the last dimension of non-scalar signals.
            time_range: Optional (start, end) time filter.
            batch_id: Optional batch index to filter by.

        Returns:
            2D numpy array (n_records, dim), or 1D if index is used on a vector.
        """
        df = self._df

        # Apply batch filter
        if batch_id is not None:
            df = df.filter(pl.col("batch") == batch_id)

        # Apply timerange filter
        if time_range is not None:
            start, end = time_range
            df = df.filter(pl.col("time").is_between(start, end))

        if path is None:
            # Return all columns for this var_type
            prefix = f"{var_type}:"
            cols = [c for c in self._df.columns if c.startswith(prefix)]
            if not cols:
                return np.empty((len(df), 0))
            arr = df.select(cols).to_numpy()
            if index is not None:
                # Interpret index globally – index into the concatenated dim
                return arr[:, index]
            return arr

        # Path-based lookup (requires model / col_map)
        if self._model is None:
            raise ValueError(
                "Path-based access requires a CompiledModel. "
                "Pass `model=` when constructing Loader."
            )

        key = (var_type, self._path_aliases.get((var_type, path), path))
        if key not in self._col_map:
            available = [p for vt, p in self._col_map if vt == var_type]
            raise KeyError(
                f"No data for {var_type}:{path!r}. "
                f"Available {var_type} paths: {available}"
            )

        info = self._col_map[key]
        col_indices = info.col_indices
        shape = info.shape

        col_names = [self._df.columns[i] for i in col_indices]
        arr = df.select(col_names).to_numpy()  # (n, k)

        if index is not None:
            # Only apply index for non-scalar signals
            is_scalar = len(shape) == 0 or (len(shape) == 1 and shape[0] == 1)
            if not is_scalar:
                n_cols = arr.shape[1]
                if index < 0 or index >= n_cols:
                    raise IndexError(
                        f"Index {index} out of range for {path} "
                        f"(shape={shape}, n_cols={n_cols})"
                    )
                return arr[:, index]  # 1D

        return arr

    # ------------------------------------------------------------------
    # Convenience accessors
    # ------------------------------------------------------------------

    def get_dataframe(self, batch_id: int | None = None) -> pl.DataFrame:
        """Get data as a Polars DataFrame, optionally filtered to a batch.

        Returns a DataFrame with the same column layout as produced by Recorder.
        """
        df = self._df
        if batch_id is not None:
            df = df.filter(pl.col("batch") == batch_id)
        return df

    def get_x(
        self,
        path: str | None = None,
        index: int | None = None,
        time_range: tuple[float, float] | None = None,
        *,
        batch_id: int | None = None,
    ) -> np.ndarray:
        """Get continuous state data."""
        return self._get_data("x", path, index, time_range, batch_id=batch_id)

    def get_xd(
        self,
        path: str | None = None,
        index: int | None = None,
        time_range: tuple[float, float] | None = None,
        *,
        batch_id: int | None = None,
    ) -> np.ndarray:
        """Get discrete state data."""
        return self._get_data("xd", path, index, time_range, batch_id=batch_id)

    def get_y(
        self,
        path: str | None = None,
        index: int | None = None,
        time_range: tuple[float, float] | None = None,
        *,
        batch_id: int | None = None,
    ) -> np.ndarray:
        """Get output data."""
        return self._get_data("y", path, index, time_range, batch_id=batch_id)

    def get_u(
        self,
        path: str | None = None,
        index: int | None = None,
        time_range: tuple[float, float] | None = None,
        *,
        batch_id: int | None = None,
    ) -> np.ndarray:
        """Get input data."""
        return self._get_data("u", path, index, time_range, batch_id=batch_id)

    def get_p(
        self,
        path: str | None = None,
        index: int | None = None,
        time_range: tuple[float, float] | None = None,
        *,
        batch_id: int | None = None,
    ) -> np.ndarray:
        """Get parameter data."""
        return self._get_data("p", path, index, time_range, batch_id=batch_id)

    def get_effect(
        self,
        path: str | None = None,
        index: int | None = None,
        time_range: tuple[float, float] | None = None,
        *,
        batch_id: int | None = None,
    ) -> np.ndarray:
        """Get effect/probe data."""
        return self._get_data("effect", path, index, time_range, batch_id=batch_id)

    # ------------------------------------------------------------------
    # Meta properties
    # ------------------------------------------------------------------

    @property
    def metadata(self) -> JsonObject:
        """Full metadata dictionary loaded from JSON."""
        return self._metadata

    @property
    def columns(self) -> list[str]:
        """Column names from metadata."""
        columns = self._metadata.get("columns", [])
        if isinstance(columns, list):
            return [str(column) for column in columns]
        return []

    @property
    def total_records(self) -> int:
        """Total number of records."""
        total_records = self._metadata.get("total_records", 0)
        return int(total_records) if isinstance(total_records, int | float) else 0

    @property
    def timestamp(self) -> str | None:
        """Original recording timestamp."""
        timestamp = self._metadata.get("timestamp")
        return str(timestamp) if timestamp is not None else None

    @property
    def save_timestamp(self) -> str | None:
        """Timestamp when data was saved."""
        save_timestamp = self._metadata.get("save_timestamp")
        return str(save_timestamp) if save_timestamp is not None else None

    @property
    def batches(self) -> list[int]:
        """Unique batch indices in the data."""
        return sorted(self._df["batch"].unique().to_list())

    @property
    def time_range(self) -> tuple[float, float]:
        """Min / max simulation time in the data."""
        return (
            float(self._df["time"].min()),  # type: ignore[arg-type]
            float(self._df["time"].max()),  # type: ignore[arg-type]
        )

    @property
    def compiled_model_info(self) -> JsonObject:
        """Compiled model metadata (if saved)."""
        info = self._metadata.get("compiled_model", {})
        return info if isinstance(info, dict) else {}

    @property
    def dataframe(self) -> pl.DataFrame:
        """Raw underlying Polars DataFrame."""
        return self._df

    @property
    def model(self) -> CompiledModel | None:
        """The CompiledModel used for path resolution, if any."""
        return self._model
