from __future__ import annotations

import asyncio
import contextlib
import json
import queue
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from typing import Literal, Protocol, TypeAlias, cast
from urllib.parse import urlsplit, urlunsplit

from websockets.asyncio.client import ClientConnection as AsyncClientConnection
from websockets.asyncio.client import connect as async_connect
from websockets.sync.client import ClientConnection as SyncClientConnection
from websockets.sync.client import connect as sync_connect

from .types import JsonObject, JsonValue, RecordRow, RowValue

DropPolicy: TypeAlias = Literal["raise", "drop_newest", "drop_oldest", "block"]

_LIVE_WS_PATH = "/api/live/ws"


def normalize_live_plot_url(url: str) -> str:
    raw = url.strip()
    if not raw:
        raw = "127.0.0.1:18000"
    if "://" not in raw:
        raw = f"ws://{raw}"
    parts = urlsplit(raw)
    scheme = parts.scheme
    if scheme == "http":
        scheme = "ws"
    elif scheme == "https":
        scheme = "wss"
    elif scheme not in {"ws", "wss"}:
        msg = f"unsupported live plot URL scheme {parts.scheme!r}"
        raise ValueError(msg)

    path = parts.path.rstrip("/")
    if not path:
        path = _LIVE_WS_PATH
    elif path != _LIVE_WS_PATH:
        path = f"{path}{_LIVE_WS_PATH}" if path != "/api/live" else _LIVE_WS_PATH

    return urlunsplit((scheme, parts.netloc, path, parts.query, parts.fragment))


@dataclass
class LivePlotStats:
    enqueued: int = 0
    sent: int = 0
    dropped: int = 0
    errors: int = 0
    last_error: str | None = None


@dataclass(frozen=True)
class LivePlotSchema:
    source_id: str
    columns: Sequence[str]
    metadata: Mapping[str, object] = field(default_factory=dict)


class LivePlotSinkProtocol(Protocol):
    def set_schema(
        self,
        columns: Sequence[str],
        metadata: Mapping[str, object] | None = None,
    ) -> None: ...

    def emit(self, row: Mapping[str, RowValue]) -> bool: ...


@dataclass(frozen=True)
class _StopItem:
    pass


_STOP = _StopItem()


class LivePlotSink:
    """Background WebSocket sink for FlyRuler Plot live curves."""

    def __init__(
        self,
        url: str = "ws://127.0.0.1:18000",
        source_id: str = "simulation",
        flush_interval: float = 0.05,
        max_batch: int = 256,
        max_queue_size: int = 8192,
        drop_policy: DropPolicy = "drop_oldest",
    ) -> None:
        self.url = normalize_live_plot_url(url)
        self.source_id = source_id
        self.flush_interval = flush_interval
        self.max_batch = max_batch
        self.drop_policy = drop_policy
        self.stats = LivePlotStats()
        self._queue: queue.Queue[RecordRow | _StopItem] = queue.Queue(
            maxsize=max_queue_size
        )
        self._schema: LivePlotSchema | None = None
        self._thread: threading.Thread | None = None
        self._closed = False

    def start(self) -> None:
        if self._closed:
            msg = "LivePlotSink is closed"
            raise RuntimeError(msg)
        if self._thread is None or not self._thread.is_alive():
            self._thread = threading.Thread(target=self._run_worker, daemon=True)
            self._thread.start()

    def set_schema(
        self,
        columns: Sequence[str],
        metadata: Mapping[str, object] | None = None,
    ) -> None:
        self._schema = LivePlotSchema(
            source_id=self.source_id,
            columns=list(columns),
            metadata=dict(metadata or {}),
        )

    def emit(self, row: Mapping[str, RowValue]) -> bool:
        if self._closed:
            return False
        self.start()
        return self._put(_record_row(row))

    def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        self._put_stop()
        if self._thread is not None:
            self._thread.join(timeout=2.0)
            self._thread = None

    def __enter__(self) -> LivePlotSink:
        self.start()
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.close()

    def _put(self, item: RecordRow) -> bool:
        if self.drop_policy == "block":
            self._queue.put(item)
            self.stats.enqueued += 1
            return True
        try:
            self._queue.put_nowait(item)
            self.stats.enqueued += 1
            return True
        except queue.Full:
            if self.drop_policy == "drop_newest":
                self.stats.dropped += 1
                return False
            if self.drop_policy == "drop_oldest":
                self._drop_oldest()
                self._queue.put_nowait(item)
                self.stats.enqueued += 1
                return True
            raise

    def _drop_oldest(self) -> None:
        try:
            self._queue.get_nowait()
            self._queue.task_done()
            self.stats.dropped += 1
        except queue.Empty:
            pass

    def _put_stop(self) -> None:
        try:
            self._queue.put_nowait(_STOP)
        except queue.Full:
            self._drop_oldest()
            self._queue.put_nowait(_STOP)

    def _run_worker(self) -> None:
        websocket: SyncClientConnection | None = None
        batch: list[RecordRow] = []
        deadline = time.monotonic() + self.flush_interval
        try:
            while True:
                timeout = max(0.0, deadline - time.monotonic())
                try:
                    item = self._queue.get(timeout=timeout)
                except queue.Empty:
                    item = None

                if item is _STOP:
                    if batch:
                        websocket = self._send_batch(sync_connect, websocket, batch)
                    return

                if item is not None:
                    batch.append(cast(RecordRow, item))
                    self._queue.task_done()

                if batch and (
                    len(batch) >= self.max_batch or time.monotonic() >= deadline
                ):
                    websocket = self._send_batch(sync_connect, websocket, batch)
                    batch = []
                    deadline = time.monotonic() + self.flush_interval
        finally:
            if websocket is not None:
                with contextlib.suppress(Exception):
                    websocket.close()

    def _send_batch(
        self,
        connect: Callable[..., SyncClientConnection],
        websocket: SyncClientConnection | None,
        rows: list[RecordRow],
    ) -> SyncClientConnection | None:
        try:
            if websocket is None:
                websocket = connect(self.url, open_timeout=1.0)
                self._send_schema(websocket)
            websocket.send(_append_message(self.source_id, rows))
            self.stats.sent += len(rows)
            return websocket
        except Exception as exc:
            self.stats.errors += 1
            self.stats.last_error = str(exc)
            self.stats.dropped += len(rows)
            if websocket is not None:
                with contextlib.suppress(Exception):
                    websocket.close()
            return None

    def _send_schema(self, websocket: SyncClientConnection) -> None:
        if self._schema is None:
            return
        websocket.send(_schema_message(self._schema))


class AsyncLivePlotSink:
    """Asyncio WebSocket sink for FlyRuler Plot live curves."""

    def __init__(
        self,
        url: str = "ws://127.0.0.1:18000",
        *,
        source_id: str = "simulation",
        flush_interval: float = 0.05,
        max_batch: int = 256,
        max_queue_size: int = 8192,
        drop_policy: DropPolicy = "drop_oldest",
    ) -> None:
        self.url = normalize_live_plot_url(url)
        self.source_id = source_id
        self.flush_interval = flush_interval
        self.max_batch = max_batch
        self.drop_policy = drop_policy
        self.stats = LivePlotStats()
        self._queue: asyncio.Queue[RecordRow | _StopItem] = asyncio.Queue(
            maxsize=max_queue_size
        )
        self._schema: LivePlotSchema | None = None
        self._worker: asyncio.Task[None] | None = None
        self._closed = False

    async def start(self) -> None:
        if self._closed:
            msg = "AsyncLivePlotSink is closed"
            raise RuntimeError(msg)
        if self._worker is None or self._worker.done():
            self._worker = asyncio.create_task(self._run_worker())

    def set_schema(
        self,
        columns: Sequence[str],
        metadata: Mapping[str, object] | None = None,
    ) -> None:
        self._schema = LivePlotSchema(
            source_id=self.source_id,
            columns=list(columns),
            metadata=dict(metadata or {}),
        )

    def emit_nowait(self, row: Mapping[str, RowValue]) -> bool:
        if self._closed:
            return False
        if self._worker is None or self._worker.done():
            self._worker = asyncio.create_task(self._run_worker())
        item = _record_row(row)
        try:
            self._queue.put_nowait(item)
            self.stats.enqueued += 1
            return True
        except asyncio.QueueFull:
            if self.drop_policy == "drop_newest":
                self.stats.dropped += 1
                return False
            if self.drop_policy == "drop_oldest":
                self._drop_oldest()
                self._queue.put_nowait(item)
                self.stats.enqueued += 1
                return True
            if self.drop_policy == "block":
                self.stats.dropped += 1
                return False
            raise

    def emit(self, row: Mapping[str, RowValue]) -> bool:
        return self.emit_nowait(row)

    async def emit_async(self, row: Mapping[str, RowValue]) -> bool:
        await self.start()
        if self.drop_policy == "block":
            await self._queue.put(_record_row(row))
            self.stats.enqueued += 1
            return True
        return self.emit_nowait(row)

    async def close(self) -> None:
        if self._closed:
            return
        self._closed = True
        if self._worker is not None:
            await self._queue.put(_STOP)
            await self._worker
            self._worker = None

    async def __aenter__(self) -> AsyncLivePlotSink:
        await self.start()
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        await self.close()

    def _drop_oldest(self) -> None:
        try:
            self._queue.get_nowait()
            self._queue.task_done()
            self.stats.dropped += 1
        except asyncio.QueueEmpty:
            pass

    async def _run_worker(self) -> None:
        websocket: AsyncClientConnection | None = None
        batch: list[RecordRow] = []
        deadline = time.monotonic() + self.flush_interval
        try:
            while True:
                timeout = max(0.0, deadline - time.monotonic())
                try:
                    item = await asyncio.wait_for(self._queue.get(), timeout=timeout)
                except TimeoutError:
                    item = None

                if item is _STOP:
                    if batch:
                        websocket = await self._send_batch(websocket, batch)
                    return

                if item is not None:
                    batch.append(cast(RecordRow, item))
                    self._queue.task_done()

                if batch and (
                    len(batch) >= self.max_batch or time.monotonic() >= deadline
                ):
                    websocket = await self._send_batch(websocket, batch)
                    batch = []
                    deadline = time.monotonic() + self.flush_interval
        finally:
            if websocket is not None:
                await websocket.close()

    async def _send_batch(
        self,
        websocket: AsyncClientConnection | None,
        rows: list[RecordRow],
    ) -> AsyncClientConnection | None:
        try:
            if websocket is None:
                websocket = await async_connect(self.url, open_timeout=1.0)
                await self._send_schema(websocket)
            await websocket.send(_append_message(self.source_id, rows))
            self.stats.sent += len(rows)
            return websocket
        except Exception as exc:
            self.stats.errors += 1
            self.stats.last_error = str(exc)
            self.stats.dropped += len(rows)
            if websocket is not None:
                await websocket.close()
            return None

    async def _send_schema(self, websocket: AsyncClientConnection) -> None:
        if self._schema is None:
            return
        await websocket.send(_schema_message(self._schema))


def _record_row(row: Mapping[str, RowValue]) -> RecordRow:
    return {str(key): value for key, value in row.items()}


def _schema_message(schema: LivePlotSchema) -> str:
    metadata = _json_metadata(schema.metadata)
    return json.dumps(
        {
            "type": "schema",
            "source_id": schema.source_id,
            "columns": list(schema.columns),
            "metadata": metadata,
        }
    )


def _append_message(source_id: str, rows: Sequence[RecordRow]) -> str:
    return json.dumps(
        {
            "type": "append",
            "source_id": source_id,
            "rows": list(rows),
        }
    )


def _json_metadata(metadata: Mapping[str, object]) -> JsonObject:
    result: JsonObject = {}
    for key, value in metadata.items():
        if value is None or isinstance(value, (str, int, float, bool)):
            result[str(key)] = value
        elif isinstance(value, list):
            result[str(key)] = [_json_metadata_item(item) for item in value]
        elif isinstance(value, dict):
            result[str(key)] = _json_metadata(value)
        else:
            result[str(key)] = str(value)
    return result


def _json_metadata_item(value: object) -> JsonValue:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, list):
        return [_json_metadata_item(item) for item in value]
    if isinstance(value, dict):
        return _json_metadata(value)
    return str(value)
