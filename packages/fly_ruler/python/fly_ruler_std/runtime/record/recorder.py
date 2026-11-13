"""同步记录器：把仿真样本规范化为扁平数组并写出 parquet 与元数据。

公开接口接受 numpy 数组、Python 序列或路径映射，记录器在边界处统一规范化，
内部只保存扁平 `np.ndarray`；parquet 保存与实时绘图共用同一套列布局。
"""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from typing import Generic, TypeVar, overload

import numpy as np
import polars as pl
from fly_ruler_core.runtime import BatchModel, RuntimeInstance

from .layout import (
    RecordSample,
    _columnar_data,
    _normalize_record_value,
)
from .types import (
    ArrayLike,
    JsonObject,
    JsonValue,
    RecordArray,
    RecordKind,
    RecordValue,
)

ArrayT = TypeVar("ArrayT")
"""后端数组类型变量。"""


class Recorder(Generic[ArrayT]):
    """把仿真样本规范化为扁平数组并写出 parquet 与元数据的记录器。"""

    @overload
    def __init__(
        self,
        model: BatchModel[ArrayT],
        output_dir: Path | str = "./results",
    ) -> None: ...

    @overload
    def __init__(
        self,
        model: RuntimeInstance[ArrayT],
        output_dir: Path | str = "./results",
    ) -> None: ...

    def __init__(
        self,
        model: RuntimeInstance[ArrayT] | BatchModel[ArrayT],
        output_dir: Path | str = "./results",
    ) -> None:
        """构造记录器并准备输出目录。

        Args:
            model: 提供单实例变量布局的标量或批量已编译模型。
            output_dir: parquet 与元数据的输出目录，默认 `./results`。
        """
        self.model = model
        """用于规范化取值与生成列名的已编译模型。"""
        self.output_dir = Path(output_dir)
        """parquet 与元数据的输出目录，构造时创建。"""
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self._samples: list[RecordSample] = []
        self._active_kinds: set[RecordKind] = set()
        self._column_cache: dict[RecordKind, list[str]] = {}

        self._metadata: JsonObject = {
            "timestamp": datetime.now().isoformat(),
            "spaces": _json_value(
                {
                    kind: [asdict(info) for info in space.infos]
                    for kind, space in model.description.spaces.items()
                }
            ),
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
        """记录一个仿真样本。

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
        values = self._normalize_values(x=x, xd=xd, y=y, u=u, p=p, effect=effect)
        self._active_kinds.update(values)

        sample = RecordSample(
            batch_idx=batch_idx,
            step=step,
            time=time,
            values=values,
        )
        self._samples.append(sample)

    def record_batch(
        self,
        times: ArrayLike,
        x: ArrayLike | None = None,
        xd: ArrayLike | None = None,
        y: ArrayLike | None = None,
        u: ArrayLike | None = None,
        p: ArrayLike | None = None,
        effect: ArrayLike | None = None,
    ) -> None:
        """记录成批仿真数据。

        `times` 形状为 `(steps,)` 或 `(batch, steps)`；其余数组形状为
        `(batch, steps, dim)`，而 `p` 也可为 `(batch, dim)` 并在各步重复。

        Args:
            times: 时间序列，形状 `(steps,)` 或 `(batch, steps)`。
            x: 连续状态，形状 `(batch, steps, dim)`。
            xd: 离散状态，形状 `(batch, steps, dim)`。
            y: 输出，形状 `(batch, steps, dim)`。
            u: 输入，形状 `(batch, steps, dim)`。
            p: 参数，形状 `(batch, steps, dim)` 或 `(batch, dim)`。
            effect: 效果或探测量，形状 `(batch, steps, dim)`。

        Raises:
            ValueError: 数据批大小与绑定的批量模型视图不一致时抛出。
        """
        times = self.model.to_numpy(times)
        x = None if x is None else self.model.to_numpy(x)
        xd = None if xd is None else self.model.to_numpy(xd)
        y = None if y is None else self.model.to_numpy(y)
        u = None if u is None else self.model.to_numpy(u)
        p = None if p is None else self.model.to_numpy(p)
        effect = None if effect is None else self.model.to_numpy(effect)
        batch_size, steps = self._batch_shape(x=x, xd=xd, y=y, u=u, effect=effect)
        if isinstance(self.model, BatchModel) and batch_size != self.model.batch_size:
            raise ValueError("Recorded batch size does not match model batch view")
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
        """清空已记录样本与活跃变量类别。"""
        self._samples.clear()
        self._active_kinds.clear()

    def save(self, filename: str = "simulation_data") -> None:
        """把已记录数据写为 parquet 与 JSON 元数据。

        Args:
            filename: 输出文件名（不含扩展名），默认 `simulation_data`。
        """
        if not self._samples:
            print("No data to save.")
            return

        print(f"Saving {len(self._samples)} records to {self.output_dir}...")
        data_dict = _columnar_data(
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

    def get_dataframe(self, batch_id: int | None = None) -> pl.DataFrame:
        """返回当前记录的列式快照，可显式筛选batch，无需保存文件。

        Args:
            batch_id: 可选轨迹编号，None保留全部轨迹。

        Returns:
            与保存Parquet相同布局的Polars数据表。
        """
        frame = pl.DataFrame(
            _columnar_data(
                self.model, self.samples, self._active_kinds, self._column_cache
            )
        )
        return frame if batch_id is None else frame.filter(pl.col("batch") == batch_id)

    @property
    def samples(self) -> tuple[RecordSample, ...]:
        """已记录样本的不可变快照。"""
        return tuple(self._samples)

    @property
    def metadata(self) -> JsonObject:
        """元数据字典的浅拷贝，含时间戳与编译模型信息。"""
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
        """通过模型空间把六类可选记录值统一为宿主数组，保留规范路径与布局。"""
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
            flat = _normalize_record_value(self.model, kind, value)
            if flat is not None:
                values[kind] = flat
        return values

    @staticmethod
    def _batch_shape(
        *,
        x: np.ndarray | None,
        xd: np.ndarray | None,
        y: np.ndarray | None,
        u: np.ndarray | None,
        effect: np.ndarray | None,
    ) -> tuple[int, int]:
        """从首个给出的动态量取得批大小和时间步数；没有任何动态量时报告错误。"""
        for value in (x, xd, y, u, effect):
            if value is not None:
                return int(value.shape[0]), int(value.shape[1])
        raise ValueError("At least one data array must be provided")


def _batch_row(
    value: np.ndarray | None,
    batch_idx: int,
    step: int,
) -> np.ndarray | None:
    """取得指定批样本与时间步的行；未提供的量保持 None。"""
    if value is None:
        return None
    return value[batch_idx, step]


def _json_value(value: object) -> JsonValue:
    """递归投影 JSON 标量、列表和字典；拒绝未声明的对象而不使用字符串降级。"""
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, (list, tuple)):
        return [_json_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): _json_value(item) for key, item in value.items()}
    raise TypeError(f"Unsupported record metadata value: {type(value).__name__}")
