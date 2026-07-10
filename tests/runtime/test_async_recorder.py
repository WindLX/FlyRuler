from __future__ import annotations

import asyncio
from collections.abc import Mapping, Sequence
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import numpy as np
import polars as pl
import pytest

from fly_ruler_std.runtime import AsyncRecorder
from fly_ruler_std.runtime.record import Recorder
from fly_ruler_std.runtime.record.live_plot import normalize_live_plot_url
from fly_ruler_std.runtime.record.types import RowValue


class _FakeSpace:
    def __init__(self) -> None:
        self.infos: list[Any] = []

    def layout_rows(self) -> list[dict[str, object]]:
        rows: list[dict[str, object]] = []
        start = 0
        for info in self.infos:
            dim = tuple(info.dim)
            size = int(np.prod(dim)) if dim else 1
            rows.append(
                {
                    "name": info.name,
                    "path": info.path,
                    "kind": "",
                    "dim": dim,
                    "unit": "",
                    "description": "",
                    "default_value": None,
                    "start": start,
                    "stop": start + size,
                    "size": size,
                }
            )
            start += size
        return rows

    def resolve(self, key: str) -> list[str]:
        for info in self.infos:
            if key in {info.name, info.path}:
                return [info.path]
        raise KeyError(key)


class _FakeModel:
    def __init__(self) -> None:
        self.x = _FakeSpace()
        self.xd = _FakeSpace()
        self.y = _FakeSpace()
        self.u = _FakeSpace()
        self.p = _FakeSpace()
        self.effects = _FakeSpace()
        self.plan = SimpleNamespace(
            continuous_states_plan=[],
            discrete_states_plan=[],
            outputs_plan=[],
            inputs_plan=[],
            parameters_plan=[],
            effect_layout=[],
        )

    def dump(self) -> dict[str, str]:
        return {"model": "fake"}


def _fake_model() -> Any:
    return cast(Any, _FakeModel())


class _CaptureLiveSink:
    def __init__(self) -> None:
        self.schema: tuple[list[str], Mapping[str, object] | None] | None = None
        self.rows: list[dict[str, RowValue]] = []

    def set_schema(
        self,
        columns: Sequence[str],
        metadata: Mapping[str, object] | None = None,
    ) -> None:
        self.schema = (list(columns), metadata)

    def emit(self, row: Mapping[str, RowValue]) -> bool:
        self.rows.append(dict(row))
        return True


def test_async_recorder_record_nowait_and_save(tmp_path: Path) -> None:
    async def scenario() -> None:
        recorder = AsyncRecorder(_fake_model(), tmp_path)
        assert recorder.record_nowait(step=0, time=0.0)
        assert recorder.record_nowait(step=1, time=0.1)
        await recorder.save("async_records")
        await recorder.close()

    asyncio.run(scenario())

    df = pl.read_parquet(tmp_path / "async_records.parquet")
    assert df["step"].to_list() == [0, 1]
    assert df["time"].to_list() == [0.0, 0.1]
    assert (tmp_path / "async_records_metadata.json").exists()


def test_async_recorder_snapshots_numpy_values(tmp_path: Path) -> None:
    async def scenario() -> AsyncRecorder[object]:
        recorder = AsyncRecorder(_fake_model(), tmp_path)
        value = np.array([1.0, 2.0])
        assert recorder.record_nowait(step=0, time=0.0, effect=value)
        value[:] = 9.0
        await recorder.flush()
        await recorder.close()
        return recorder

    recorder = asyncio.run(scenario())
    assert recorder.recorder.samples[0].values["effect"].tolist() == [1.0, 2.0]


def test_async_recorder_drop_newest_when_queue_full(tmp_path: Path) -> None:
    async def scenario() -> AsyncRecorder[object]:
        recorder = AsyncRecorder(
            _fake_model(),
            tmp_path,
            max_queue_size=1,
            drop_policy="drop_newest",
        )
        assert recorder.record_nowait(step=0, time=0.0)
        accepted = recorder.record_nowait(step=1, time=0.1)
        assert not accepted
        await recorder.flush()
        await recorder.close()
        return recorder

    recorder = asyncio.run(scenario())
    assert [sample.step for sample in recorder.recorder.samples] == [0]


def test_async_recorder_drop_oldest_when_queue_full(tmp_path: Path) -> None:
    async def scenario() -> AsyncRecorder[object]:
        recorder = AsyncRecorder(
            _fake_model(),
            tmp_path,
            max_queue_size=1,
            drop_policy="drop_oldest",
        )
        assert recorder.record_nowait(step=0, time=0.0)
        assert recorder.record_nowait(step=1, time=0.1)
        await recorder.flush()
        await recorder.close()
        return recorder

    recorder = asyncio.run(scenario())
    assert [sample.step for sample in recorder.recorder.samples] == [1]


def test_async_recorder_raise_when_queue_full(tmp_path: Path) -> None:
    async def scenario() -> None:
        recorder = AsyncRecorder(_fake_model(), tmp_path, max_queue_size=1)
        assert recorder.record_nowait(step=0, time=0.0)
        with pytest.raises(asyncio.QueueFull):
            recorder.record_nowait(step=1, time=0.1)
        await recorder.close()

    asyncio.run(scenario())


def test_async_recorder_context_manager_closes(tmp_path: Path) -> None:
    async def scenario() -> None:
        async with AsyncRecorder(_fake_model(), tmp_path) as recorder:
            await recorder.record(step=0, time=0.0)
        assert recorder._closed

    asyncio.run(scenario())


def test_recorder_live_sink_uses_parquet_column_names(tmp_path: Path) -> None:
    model = _fake_model()
    model.plan.outputs_plan = [(0, 2, [2], "Root.y")]
    model.y.infos = [SimpleNamespace(path="Root.y", name="Root.y", dim=(2,))]
    sink = _CaptureLiveSink()
    recorder = Recorder(model, tmp_path, live_sink=sink)

    recorder.record(step=3, time=0.25, y=np.array([1.0, 2.0]))
    recorder.save("live_schema")

    assert sink.schema is not None
    columns, metadata = sink.schema
    assert columns == ["batch", "step", "time", "y:Root.y[0]", "y:Root.y[1]"]
    assert metadata is not None
    assert metadata["compiled_model"] == {"model": "fake"}
    assert sink.rows == [
        {
            "batch": 0,
            "step": 3,
            "time": 0.25,
            "y:Root.y[0]": 1.0,
            "y:Root.y[1]": 2.0,
        }
    ]

    df = pl.read_parquet(tmp_path / "live_schema.parquet")
    assert df.columns == columns


def test_recorder_mapping_input_is_normalized_once(tmp_path: Path) -> None:
    model = _fake_model()
    model.plan.outputs_plan = [(0, 2, [2], "Root.y")]
    model.y.infos = [SimpleNamespace(path="Root.y", name="Root.y", dim=(2,))]
    model.y.resolve = lambda key: ["Root.y"] if key == "out" else [key]

    recorder = Recorder(model, tmp_path)
    recorder.record(step=0, time=0.0, y={"out": [3.0, 4.0]})

    sample = recorder.samples[0]
    assert sample.values["y"].tolist() == [3.0, 4.0]


def test_live_plot_url_normalization() -> None:
    assert (
        normalize_live_plot_url("127.0.0.1:18000") == "ws://127.0.0.1:18000/api/live/ws"
    )
    assert (
        normalize_live_plot_url("http://127.0.0.1:18000")
        == "ws://127.0.0.1:18000/api/live/ws"
    )
    assert (
        normalize_live_plot_url("ws://127.0.0.1:18000/api/live/ws")
        == "ws://127.0.0.1:18000/api/live/ws"
    )
