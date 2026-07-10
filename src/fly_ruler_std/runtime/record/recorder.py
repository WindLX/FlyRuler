from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Generic, TypeVar, cast

import numpy as np
import polars as pl
from fly_ruler_core import CompiledModel

from .layout import (
    RecordSample,
    columnar_data,
    normalize_record_value,
    prefixed_columns,
    row_from_sample,
)
from .live_plot import LivePlotSinkProtocol
from .types import JsonObject, JsonValue, RecordArray, RecordKind, RecordValue

ArrayT = TypeVar("ArrayT")


class Recorder(Generic[ArrayT]):
    """
    Flexible data recorder for FlyRuler simulations.

    Public calls may pass numpy arrays, Python sequences, or path/name mappings
    for convenience. The recorder normalizes those values at the boundary and
    stores only flat ``np.ndarray`` payloads internally. Parquet saving and live
    plotting share the same layout and row builder, so their column order stays
    aligned.
    """

    def __init__(
        self,
        model: CompiledModel[ArrayT],
        output_dir: Path | str = "./results",
        live_sink: LivePlotSinkProtocol | None = None,
    ) -> None:
        self.model = model
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self.live_sink = live_sink
        self._live_schema_columns: list[str] | None = None

        self._samples: list[RecordSample] = []
        self._active_kinds: set[RecordKind] = set()
        self._column_cache: dict[RecordKind, list[str]] = {}

        self._metadata: JsonObject = {
            "timestamp": datetime.now().isoformat(),
            "compiled_model": {
                str(key): _json_value(value) for key, value in self.model.dump().items()
            },
        }

    def record(
        self,
        step: int,
        time: float,
        x: RecordValue = None,
        xd: RecordValue = None,
        y: RecordValue = None,
        u: RecordValue = None,
        p: RecordValue = None,
        effect: RecordValue = None,
        batch_idx: int = 0,
    ) -> None:
        """Record one simulation sample."""
        values = self._normalize_values(x=x, xd=xd, y=y, u=u, p=p, effect=effect)
        self._active_kinds.update(values)

        sample = RecordSample(
            batch_idx=batch_idx,
            step=step,
            time=time,
            values=values,
        )
        self._samples.append(sample)

        if self.live_sink is not None:
            self._emit_live_sample(sample)

    def record_batch(
        self,
        times: np.ndarray,
        x: np.ndarray | None = None,
        xd: np.ndarray | None = None,
        y: np.ndarray | None = None,
        u: np.ndarray | None = None,
        p: np.ndarray | None = None,
        effect: np.ndarray | None = None,
    ) -> None:
        """
        Record batch simulation data.

        ``times`` has shape ``(steps,)`` or ``(batch, steps)``. Other arrays use
        ``(batch, steps, dim)`` except ``p``, which may also be ``(batch, dim)``
        and will be repeated over steps.
        """
        batch_size, steps = self._batch_shape(x=x, xd=xd, y=y, u=u, effect=effect)
        if times.ndim == 1:
            times = np.tile(times, (batch_size, 1))

        for batch_idx in range(batch_size):
            for step in range(steps):
                p_row = None
                if p is not None:
                    p_row = p[batch_idx, step] if p.ndim == 3 else p[batch_idx]
                self.record(
                    step=step,
                    time=float(times[batch_idx, step]),
                    x=_batch_row(x, batch_idx, step),
                    xd=_batch_row(xd, batch_idx, step),
                    y=_batch_row(y, batch_idx, step),
                    u=_batch_row(u, batch_idx, step),
                    p=p_row,
                    effect=_batch_row(effect, batch_idx, step),
                    batch_idx=batch_idx,
                )

    def clear(self) -> None:
        """Clear all recorded data."""
        self._samples.clear()
        self._active_kinds.clear()
        self._live_schema_columns = None

    def save(self, filename: str = "simulation_data") -> None:
        """Save recorded data to parquet and JSON metadata."""
        if not self._samples:
            print("No data to save.")
            return

        print(f"Saving {len(self._samples)} records to {self.output_dir}...")
        data_dict = columnar_data(
            self.model,
            self._samples,
            self._active_kinds,
            self._column_cache,
        )
        df = pl.DataFrame(data_dict)

        parquet_path = self.output_dir / f"{filename}.parquet"
        df.write_parquet(parquet_path)
        print(f"Data saved to {parquet_path}")

        self._metadata["total_records"] = len(self._samples)
        self._metadata["save_timestamp"] = datetime.now().isoformat()
        self._metadata["columns"] = list(data_dict.keys())

        meta_path = self.output_dir / f"{filename}_metadata.json"
        with open(meta_path, "w") as f:
            json.dump(self._metadata, f, indent=2)
        print(f"Metadata saved to {meta_path}")

    @property
    def samples(self) -> tuple[RecordSample, ...]:
        return tuple(self._samples)

    @property
    def metadata(self) -> JsonObject:
        return dict(self._metadata)

    def _normalize_values(
        self,
        x: RecordValue,
        xd: RecordValue,
        y: RecordValue,
        u: RecordValue,
        p: RecordValue,
        effect: RecordValue,
    ) -> dict[RecordKind, RecordArray]:
        values: dict[RecordKind, RecordArray] = {}
        items: tuple[tuple[RecordKind, RecordValue], ...] = (
            ("x", x),
            ("xd", xd),
            ("y", y),
            ("u", u),
            ("p", p),
            ("effect", effect),
        )
        for kind, value in items:
            flat = normalize_record_value(self.model, kind, value)
            if flat is not None:
                values[kind] = flat
        return values

    def _emit_live_sample(self, sample: RecordSample) -> None:
        if self.live_sink is None:
            return
        columns = prefixed_columns(self.model, self._active_kinds, self._column_cache)
        if columns != self._live_schema_columns:
            self.live_sink.set_schema(columns, self._metadata)
            self._live_schema_columns = columns
        self.live_sink.emit(
            row_from_sample(
                self.model,
                sample,
                self._active_kinds,
                self._column_cache,
            )
        )

    @staticmethod
    def _batch_shape(
        *,
        x: np.ndarray | None,
        xd: np.ndarray | None,
        y: np.ndarray | None,
        u: np.ndarray | None,
        effect: np.ndarray | None,
    ) -> tuple[int, int]:
        for value in (x, xd, y, u, effect):
            if value is not None:
                return int(value.shape[0]), int(value.shape[1])
        raise ValueError("At least one data array must be provided")


def _batch_row(
    value: np.ndarray | None,
    batch_idx: int,
    step: int,
) -> np.ndarray | None:
    if value is None:
        return None
    return value[batch_idx, step]


def _json_value(value: object) -> JsonValue:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    return cast(JsonValue, str(value))
