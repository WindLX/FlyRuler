from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Generic, Literal, TypeAlias, TypeVar, cast

import numpy as np
from fly_ruler_core import CompiledModel

from .layout import normalize_record_value
from .live_plot import LivePlotSinkProtocol
from .recorder import Recorder
from .types import RecordArray, RecordKind, RecordValue

DropPolicy: TypeAlias = Literal["raise", "drop_newest", "drop_oldest"]
ArrayT = TypeVar("ArrayT")


@dataclass(frozen=True)
class _RecordItem:
    step: int
    time: float
    values: dict[RecordKind, RecordArray]
    batch_idx: int = 0


@dataclass(frozen=True)
class _StopItem:
    pass


_STOP = _StopItem()


class AsyncRecorder(Generic[ArrayT]):
    """Non-blocking asyncio wrapper around :class:`Recorder`.

    Values are normalized and copied before entering the queue. The worker only
    forwards flat numpy arrays to ``Recorder.record`` and parquet writes still run
    in a worker thread.
    """

    def __init__(
        self,
        model: CompiledModel[ArrayT],
        output_dir: Path | str = "./results",
        max_queue_size: int = 0,
        drop_policy: DropPolicy = "raise",
        live_sink: LivePlotSinkProtocol | None = None,
    ) -> None:
        if max_queue_size < 0:
            msg = "max_queue_size must be >= 0"
            raise ValueError(msg)
        if drop_policy not in {"raise", "drop_newest", "drop_oldest"}:
            msg = f"invalid drop_policy {drop_policy!r}"
            raise ValueError(msg)
        self.recorder = Recorder(model, output_dir, live_sink=live_sink)
        self.drop_policy = drop_policy
        self._queue: asyncio.Queue[_RecordItem | _StopItem] = asyncio.Queue(
            maxsize=max_queue_size
        )
        self._worker: asyncio.Task[None] | None = None
        self._closed = False

    @property
    def pending(self) -> int:
        return self._queue.qsize()

    async def start(self) -> None:
        if self._closed:
            msg = "AsyncRecorder is closed"
            raise RuntimeError(msg)
        if self._worker is None or self._worker.done():
            self._worker = asyncio.create_task(self._run_worker())

    async def record(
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
        await self.start()
        await self._queue.put(
            self._make_item(
                step=step,
                time=time,
                x=x,
                xd=xd,
                y=y,
                u=u,
                p=p,
                effect=effect,
                batch_idx=batch_idx,
            )
        )

    def record_nowait(
        self,
        *,
        step: int,
        time: float,
        x: RecordValue = None,
        xd: RecordValue = None,
        y: RecordValue = None,
        u: RecordValue = None,
        p: RecordValue = None,
        effect: RecordValue = None,
        batch_idx: int = 0,
    ) -> bool:
        if self._closed:
            msg = "AsyncRecorder is closed"
            raise RuntimeError(msg)
        if self._worker is None or self._worker.done():
            self._worker = asyncio.create_task(self._run_worker())
        item = self._make_item(
            step=step,
            time=time,
            x=x,
            xd=xd,
            y=y,
            u=u,
            p=p,
            effect=effect,
            batch_idx=batch_idx,
        )
        try:
            self._queue.put_nowait(item)
            return True
        except asyncio.QueueFull:
            if self.drop_policy == "drop_newest":
                return False
            if self.drop_policy == "drop_oldest":
                self._drop_oldest()
                self._queue.put_nowait(item)
                return True
            raise

    async def flush(self) -> None:
        await self.start()
        await self._queue.join()

    async def save(self, filename: str = "simulation_data") -> None:
        await self.flush()
        await asyncio.to_thread(self.recorder.save, filename)

    async def close(
        self,
        *,
        save: bool = False,
        filename: str = "simulation_data",
    ) -> None:
        if self._closed:
            return
        if save:
            await self.save(filename)
        elif self._worker is not None:
            await self.flush()
        self._closed = True
        if self._worker is not None:
            await self._queue.put(_STOP)
            await self._worker
            self._worker = None

    async def __aenter__(self) -> AsyncRecorder[ArrayT]:
        await self.start()
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        await self.close()

    def _make_item(
        self,
        *,
        step: int,
        time: float,
        x: RecordValue,
        xd: RecordValue,
        y: RecordValue,
        u: RecordValue,
        p: RecordValue,
        effect: RecordValue,
        batch_idx: int,
    ) -> _RecordItem:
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
            flat = normalize_record_value(
                self.recorder.model,
                kind,
                value,
            )
            if flat is not None:
                values[kind] = np.asarray(flat, dtype=float).reshape(-1).copy()
        return _RecordItem(step=step, time=time, values=values, batch_idx=batch_idx)

    def _drop_oldest(self) -> None:
        try:
            self._queue.get_nowait()
            self._queue.task_done()
        except asyncio.QueueEmpty:
            pass

    async def _run_worker(self) -> None:
        while True:
            item = await self._queue.get()
            try:
                if item is _STOP:
                    return
                record_item = cast(_RecordItem, item)
                await asyncio.to_thread(
                    self.recorder.record,
                    step=record_item.step,
                    time=record_item.time,
                    x=record_item.values.get("x"),
                    xd=record_item.values.get("xd"),
                    y=record_item.values.get("y"),
                    u=record_item.values.get("u"),
                    p=record_item.values.get("p"),
                    effect=record_item.values.get("effect"),
                    batch_idx=record_item.batch_idx,
                )
            finally:
                self._queue.task_done()
