from __future__ import annotations

import asyncio
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
from fly_ruler_core import CompiledModel

from .recorder import Recorder

DropPolicy = Literal["raise", "drop_newest", "drop_oldest"]


@dataclass(frozen=True)
class _RecordItem:
    step: int
    time: float
    x: Any = None
    xd: Any = None
    y: Any = None
    u: Any = None
    p: Any = None
    monitor: Any = None
    batch_idx: int = 0


_STOP = object()


class AsyncRecorder:
    """Non-blocking asyncio wrapper around :class:`Recorder`.

    The public API is intentionally small:

    - ``record_nowait(...)`` snapshots values and enqueues them immediately.
    - ``await record(...)`` applies backpressure if the queue is full.
    - ``await save(...)`` drains pending records and writes parquet/metadata in
      a worker thread.

    This keeps realtime loops from doing parquet writes or heavy vector
    conversion on the event loop tick.
    """

    def __init__(
        self,
        model: CompiledModel,
        output_dir: Path | str = "./results",
        *,
        max_queue_size: int = 0,
        drop_policy: DropPolicy = "raise",
    ) -> None:
        if max_queue_size < 0:
            msg = "max_queue_size must be >= 0"
            raise ValueError(msg)
        if drop_policy not in {"raise", "drop_newest", "drop_oldest"}:
            msg = f"invalid drop_policy {drop_policy!r}"
            raise ValueError(msg)
        self.recorder = Recorder(model, output_dir)
        self.drop_policy = drop_policy
        self._queue: asyncio.Queue[_RecordItem | object] = asyncio.Queue(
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
        *,
        step: int,
        time: float,
        x: Any = None,
        xd: Any = None,
        y: Any = None,
        u: Any = None,
        p: Any = None,
        monitor: Any = None,
        batch_idx: int = 0,
    ) -> None:
        await self.start()
        item = self._make_item(
            step=step,
            time=time,
            x=x,
            xd=xd,
            y=y,
            u=u,
            p=p,
            monitor=monitor,
            batch_idx=batch_idx,
        )
        await self._queue.put(item)

    def record_nowait(
        self,
        *,
        step: int,
        time: float,
        x: Any = None,
        xd: Any = None,
        y: Any = None,
        u: Any = None,
        p: Any = None,
        monitor: Any = None,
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
            monitor=monitor,
            batch_idx=batch_idx,
        )
        try:
            self._queue.put_nowait(item)
            return True
        except asyncio.QueueFull:
            if self.drop_policy == "drop_newest":
                return False
            if self.drop_policy == "drop_oldest":
                try:
                    self._queue.get_nowait()
                    self._queue.task_done()
                except asyncio.QueueEmpty:
                    pass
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

    async def __aenter__(self) -> AsyncRecorder:
        await self.start()
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        await self.close()

    def _make_item(
        self,
        *,
        step: int,
        time: float,
        x: Any,
        xd: Any,
        y: Any,
        u: Any,
        p: Any,
        monitor: Any,
        batch_idx: int,
    ) -> _RecordItem:
        return _RecordItem(
            step=step,
            time=time,
            x=_snapshot_value(x),
            xd=_snapshot_value(xd),
            y=_snapshot_value(y),
            u=_snapshot_value(u),
            p=_snapshot_value(p),
            monitor=_snapshot_value(monitor),
            batch_idx=batch_idx,
        )

    async def _run_worker(self) -> None:
        while True:
            item = await self._queue.get()
            try:
                if item is _STOP:
                    return
                if not isinstance(item, _RecordItem):
                    msg = f"unexpected async recorder queue item {item!r}"
                    raise TypeError(msg)
                await asyncio.to_thread(
                    self.recorder.record,
                    step=item.step,
                    time=item.time,
                    x=item.x,
                    xd=item.xd,
                    y=item.y,
                    u=item.u,
                    p=item.p,
                    monitor=item.monitor,
                    batch_idx=item.batch_idx,
                )
            finally:
                self._queue.task_done()


def _snapshot_value(value: Any) -> Any:
    if value is None:
        return None
    if isinstance(value, np.ndarray):
        return value.copy()
    if isinstance(value, Mapping):
        return {key: _snapshot_value(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return np.asarray(value).copy()
    return value
