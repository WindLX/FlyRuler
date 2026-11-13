"""非阻塞异步记录器：用 asyncio 队列包装同步 `Recorder`。

取值进入队列前已规范化并复制，工作协程只把扁平 numpy 数组转交
`Recorder.record`，parquet 写入仍在线程池中执行。
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass
from pathlib import Path
from typing import Generic, Literal, TypeVar, cast, overload

from fly_ruler_core.runtime import BatchModel, RuntimeInstance

from .layout import _normalize_record_value
from .recorder import Recorder
from .types import RecordArray, RecordKind, RecordValue

type DropPolicy = Literal["raise", "drop_newest", "drop_oldest"]
ArrayT = TypeVar("ArrayT")
"""后端数组类型变量。"""


@dataclass(frozen=True)
class _RecordItem:
    """队列中的独立样本快照，携带步数、秒时间、宿主数组与批样本编号。"""

    step: int
    time: float
    values: dict[RecordKind, RecordArray]
    batch_idx: int = 0


@dataclass(frozen=True)
class _StopItem:
    """仅用于终止记录工作者的身份哨兵，不表示一个空样本。"""

    pass


_STOP = _StopItem()


class AsyncRecorder(Generic[ArrayT]):
    """用 asyncio 队列包装 `Recorder` 的非阻塞异步记录器。

    取值进入队列前已规范化并复制，工作协程只把扁平 numpy 数组转交
    `Recorder.record`，parquet 写入仍在线程池中执行。
    """

    @overload
    def __init__(
        self,
        model: BatchModel[ArrayT],
        output_dir: Path | str = "./results",
        max_queue_size: int = 0,
        drop_policy: DropPolicy = "raise",
    ) -> None: ...

    @overload
    def __init__(
        self,
        model: RuntimeInstance[ArrayT],
        output_dir: Path | str = "./results",
        max_queue_size: int = 0,
        drop_policy: DropPolicy = "raise",
    ) -> None: ...

    def __init__(
        self,
        model: RuntimeInstance[ArrayT] | BatchModel[ArrayT],
        output_dir: Path | str = "./results",
        max_queue_size: int = 0,
        drop_policy: DropPolicy = "raise",
    ) -> None:
        """构造异步记录器。

        Args:
            model: 提供单实例变量布局的标量或批量已编译模型。
            output_dir: parquet 与元数据的输出目录，默认 `./results`。
            max_queue_size: 队列容量；0 表示无界。
            drop_policy: 队列满时的策略，`raise`、`drop_newest` 或
                `drop_oldest`，默认 `raise`。

        Raises:
            ValueError: `max_queue_size` 为负数或 `drop_policy` 不是允许值。
        """
        if max_queue_size < 0:
            msg = "max_queue_size must be >= 0"
            raise ValueError(msg)
        if drop_policy not in {"raise", "drop_newest", "drop_oldest"}:
            msg = f"invalid drop_policy {drop_policy!r}"
            raise ValueError(msg)
        self.recorder = cast(Recorder[ArrayT], Recorder(model, output_dir))
        """底层同步记录器。"""
        self.drop_policy = drop_policy
        """队列满时采用的丢弃策略。"""
        self._queue: asyncio.Queue[_RecordItem | _StopItem] = asyncio.Queue(
            maxsize=max_queue_size
        )
        self._worker: asyncio.Task[None] | None = None
        self._closed = False

    @property
    def pending(self) -> int:
        """当前队列中待处理样本的数量。"""
        return self._queue.qsize()

    async def start(self) -> None:
        """启动后台工作协程，已启动则不重复创建。

        Raises:
            RuntimeError: 记录器已关闭。
        """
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
        """把单个样本放入队列并在需要时启动工作协程。

        Args:
            step: 仿真步数索引。
            time: 仿真时间，单位秒。
            x: 连续状态，支持数组、序列或路径映射；`None` 表示不记录。
            xd: 离散状态，取值形式同 `x`。
            y: 输出，取值形式同 `x`。
            u: 输入，取值形式同 `x`。
            p: 参数，取值形式同 `x`。
            effect: 效果或探测量，取值形式同 `x`。
            batch_idx: 批次索引，默认 0。
        """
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
        """尝试立即把单个样本放入队列，不等待队列腾出空间。

        Args:
            step: 仿真步数索引。
            time: 仿真时间，单位秒。
            x: 连续状态，支持数组、序列或路径映射；`None` 表示不记录。
            xd: 离散状态，取值形式同 `x`。
            y: 输出，取值形式同 `x`。
            u: 输入，取值形式同 `x`。
            p: 参数，取值形式同 `x`。
            effect: 效果或探测量，取值形式同 `x`。
            batch_idx: 批次索引，默认 0。

        Returns:
            `True` 表示已入队；策略丢弃或替换旧样本时返回 `False`。

        Raises:
            RuntimeError: 记录器已关闭。
            asyncio.QueueFull: 队列已满且策略为 `raise`。
        """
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
        """等待队列中所有样本被处理完毕。"""
        await self.start()
        await self._queue.join()

    async def save(self, filename: str = "simulation_data") -> None:
        """先清空队列，再在线程池中写出数据文件。

        Args:
            filename: 输出文件名（不含扩展名），默认 `simulation_data`。
        """
        await self.flush()
        await asyncio.to_thread(self.recorder.save, filename)

    async def close(
        self,
        *,
        save: bool = False,
        filename: str = "simulation_data",
    ) -> None:
        """关闭记录器并回收后台工作协程，重复调用无副作用。

        Args:
            save: 关闭前是否写出数据文件，默认 `False`。
            filename: `save` 为 `True` 时使用的文件名。
        """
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
        """启动本记录器的后台工作者并返回当前实例。"""
        await self.start()
        return self

    async def __aexit__(self, exc_type: object, exc: object, tb: object) -> None:
        """等待已接收样本完成并关闭工作者，向调用方传播关闭错误。"""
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
        """规范化并快照一次入队样本，避免调用方后续修改数组改变待写数据。"""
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
            flat = _normalize_record_value(
                self.recorder.model,
                kind,
                value,
            )
            if flat is not None:
                values[kind] = flat
        return _RecordItem(step=step, time=time, values=values, batch_idx=batch_idx)

    def _drop_oldest(self) -> None:
        """移除一个尚未写入的最旧样本并结清队列计数；队列已空时不操作。"""
        try:
            self._queue.get_nowait()
            self._queue.task_done()
        except asyncio.QueueEmpty:
            pass

    async def _run_worker(self) -> None:
        """串行写入队列样本，遇身份终止哨兵退出，并为取出的每项结清队列计数。"""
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
