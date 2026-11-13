from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any, cast

import numpy as np
import polars as pl
import pytest
from fly_ruler_core.model.description import (
    ModelDescription,
    VariableInfo,
    VariableSpaceDescription,
)
from fly_ruler_std.runtime.record import AsyncRecorder, Recorder


class _FakeSpace:
    def __init__(self) -> None:
        self.infos: tuple[VariableInfo, ...] = ()

    @property
    def total_size(self) -> int:
        return sum(info.size for info in self.infos)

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

    @property
    def description(self) -> ModelDescription:
        spaces = {
            "x": self.x,
            "xd": self.xd,
            "y": self.y,
            "u": self.u,
            "p": self.p,
            "effects": self.effects,
        }
        return ModelDescription(
            "fake",
            (),
            {
                kind: VariableSpaceDescription(kind, space.total_size, space.infos)
                for kind, space in spaces.items()
            },
            (),
        )

    def dump(self) -> dict[str, str]:
        return {"model": "fake"}

    def to_numpy(self, value: object, *, copy: bool = True) -> np.ndarray:
        if copy:
            return np.array(value, dtype=np.float64, order="C", copy=True)
        return np.asarray(value, dtype=np.float64, order="C")


def _fake_model() -> Any:
    return cast(Any, _FakeModel())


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


def test_async_recorder_flattens_mapping_matrices_in_row_major_order(
    tmp_path: Path,
) -> None:
    async def scenario() -> AsyncRecorder[object]:
        model = _fake_model()
        model.effects.infos = (
            VariableInfo(
                name="Root.block::matrix",
                path="Root.block::matrix",
                dim=(2, 2),
                start=0,
                size=4,
                kind="effects",
                unit="",
                description="",
                has_default=False,
            ),
        )
        recorder = AsyncRecorder(model, tmp_path)
        assert recorder.record_nowait(
            step=0,
            time=0.0,
            effect={"Root.block::matrix": [[1.0, 2.0], [3.0, 4.0]]},
        )
        await recorder.flush()
        await recorder.close()
        return recorder

    recorder = asyncio.run(scenario())
    assert recorder.recorder.samples[0].values["effect"].tolist() == [
        1.0,
        2.0,
        3.0,
        4.0,
    ]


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


def test_recorder_mapping_input_is_normalized_once(tmp_path: Path) -> None:
    model = _fake_model()
    model.y.infos = (
        VariableInfo(
            path="Root.y",
            name="Root.y",
            dim=(2,),
            start=0,
            size=2,
            kind="y",
            unit="",
            description="",
            has_default=False,
        ),
    )
    model.y.resolve = lambda key: ["Root.y"] if key == "out" else [key]

    recorder = Recorder(model, tmp_path)
    recorder.record(step=0, time=0.0, y={"out": [3.0, 4.0]})

    sample = recorder.samples[0]
    assert sample.values["y"].tolist() == [3.0, 4.0]
