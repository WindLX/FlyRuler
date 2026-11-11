"""仿真数据加载器：读取 `Recorder` 写出的 parquet 与 JSON 元数据。

配合 `RuntimeInstance` 可按完整信号路径访问各变量空间，并支持索引、时间区间与
批次过滤。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import cast

import numpy as np
import polars as pl
from fly_ruler_core.runtime.batch import BatchModel
from fly_ruler_core.runtime.instance import RuntimeInstance

from .types import JsonObject


@dataclass(frozen=True)
class _ColumnInfo:
    col_indices: list[int]
    shape: list[int]


class Loader:
    """读取 `Recorder` 写出的 parquet 与 JSON 元数据。

    配合 `RuntimeInstance` 可按完整信号路径访问各变量空间，并支持索引、时间区间
    与批次过滤。

    Examples:
        ```python
        loader = Loader("./results_step", model=compiled_model)
        x_data = loader.get_x("Root.ss::x")          # 全部步, 形状 (N, 2)
        x0 = loader.get_x("Root.ss::x", index=0)      # 只取第一个元素
        subset = loader.get_x(time_range=(0.0, 1.0))  # 按时间过滤
        ```
    """

    _COL_PATTERN = re.compile(r"^([^:]+):(.+?)(?:\[([^\[\]]*)\])?$")

    def __init__(
        self,
        data_dir: Path | str,
        filename: str = "simulation_data",
        *,
        model: RuntimeInstance | BatchModel | None = None,
    ):
        """从输出目录加载 parquet 与元数据并建立路径索引。

        Args:
            data_dir: 存放 parquet 与元数据的目录。
            filename: 数据文件名（不含扩展名），默认 `simulation_data`。
            model: 可选编译模型；按完整列读取无需模型，路径与形状解析需要模型。
        """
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
        if model is not None:
            self._build_column_map()

    # ------------------------------------------------------------------
    # Column parsing & mapping
    # ------------------------------------------------------------------

    @staticmethod
    def _parse_column_name(col: str) -> tuple[str, str, tuple[int, ...] | None]:
        """把 `x:Root.ss::x[0]` 这样的列名拆成 `(var_type, path, index)`。"""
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
        """借助 `RuntimeInstance` 建立 `(var_type, path)` 到列下标与形状的映射。"""
        self._col_map.clear()

        if self._model is None:
            raise ValueError("Path-based access requires model=")

        # Build shape lookup from model plans
        shape_lookup: dict[tuple[str, str], list[int]] = {}

        space_map = {
            "x": self._model.x,
            "xd": self._model.xd,
            "y": self._model.y,
            "u": self._model.u,
            "p": self._model.p,
        }

        for var_type, space in space_map.items():
            for info in space.infos:
                shape_lookup[(var_type, info.path)] = list(info.dim)

        for info in self._model.effects.infos:
            shape_lookup[("effect", info.path)] = list(info.dim)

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
        """按变量类别取值，是 `get_x` 等公开方法的共同实现。

        Args:
            var_type: 变量类别，取 `x`、`xd`、`y`、`u`、`p`、`effect` 之一。
            path: 信号完整路径（需要 `model`）；为 `None` 时返回该类别下的所有列。
            index: 非标量信号末维上的可选下标。
            time_range: 可选的 `(起始, 结束)` 时间过滤。
            batch_id: 可选的批次下标过滤。

        Returns:
            二维数组 `(n_records, dim)`；对标量信号使用 `index` 时返回一维数组。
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
                "Path-based access requires a RuntimeInstance. "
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
        """返回底层数据表，可按批次过滤。

        Args:
            batch_id: 批次索引；`None` 表示不按批次过滤。

        Returns:
            与 `Recorder` 相同列布局的 Polars DataFrame。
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
        """取连续状态数据。

        Args:
            path: 完整信号路径；`None` 表示该空间的全部列。
            index: 非标量信号最后一维的索引；标量信号忽略。
            time_range: `(起, 止)` 时间区间，闭区间，单位秒。
            batch_id: 批次索引；`None` 表示不按批次过滤。

        Returns:
            形状 `(记录数, 维度)` 的数组；对标量信号使用 `index` 时为一维。
        """
        return self._get_data("x", path, index, time_range, batch_id=batch_id)

    def get_xd(
        self,
        path: str | None = None,
        index: int | None = None,
        time_range: tuple[float, float] | None = None,
        *,
        batch_id: int | None = None,
    ) -> np.ndarray:
        """取离散状态数据。

        Args:
            path: 完整信号路径；`None` 表示该空间的全部列。
            index: 非标量信号最后一维的索引；标量信号忽略。
            time_range: `(起, 止)` 时间区间，闭区间，单位秒。
            batch_id: 批次索引；`None` 表示不按批次过滤。

        Returns:
            形状 `(记录数, 维度)` 的数组；对标量信号使用 `index` 时为一维。
        """
        return self._get_data("xd", path, index, time_range, batch_id=batch_id)

    def get_y(
        self,
        path: str | None = None,
        index: int | None = None,
        time_range: tuple[float, float] | None = None,
        *,
        batch_id: int | None = None,
    ) -> np.ndarray:
        """取输出数据。

        Args:
            path: 完整信号路径；`None` 表示该空间的全部列。
            index: 非标量信号最后一维的索引；标量信号忽略。
            time_range: `(起, 止)` 时间区间，闭区间，单位秒。
            batch_id: 批次索引；`None` 表示不按批次过滤。

        Returns:
            形状 `(记录数, 维度)` 的数组；对标量信号使用 `index` 时为一维。
        """
        return self._get_data("y", path, index, time_range, batch_id=batch_id)

    def get_u(
        self,
        path: str | None = None,
        index: int | None = None,
        time_range: tuple[float, float] | None = None,
        *,
        batch_id: int | None = None,
    ) -> np.ndarray:
        """取输入数据。

        Args:
            path: 完整信号路径；`None` 表示该空间的全部列。
            index: 非标量信号最后一维的索引；标量信号忽略。
            time_range: `(起, 止)` 时间区间，闭区间，单位秒。
            batch_id: 批次索引；`None` 表示不按批次过滤。

        Returns:
            形状 `(记录数, 维度)` 的数组；对标量信号使用 `index` 时为一维。
        """
        return self._get_data("u", path, index, time_range, batch_id=batch_id)

    def get_p(
        self,
        path: str | None = None,
        index: int | None = None,
        time_range: tuple[float, float] | None = None,
        *,
        batch_id: int | None = None,
    ) -> np.ndarray:
        """取参数数据。

        Args:
            path: 完整信号路径；`None` 表示该空间的全部列。
            index: 非标量信号最后一维的索引；标量信号忽略。
            time_range: `(起, 止)` 时间区间，闭区间，单位秒。
            batch_id: 批次索引；`None` 表示不按批次过滤。

        Returns:
            形状 `(记录数, 维度)` 的数组；对标量信号使用 `index` 时为一维。
        """
        return self._get_data("p", path, index, time_range, batch_id=batch_id)

    def get_effect(
        self,
        path: str | None = None,
        index: int | None = None,
        time_range: tuple[float, float] | None = None,
        *,
        batch_id: int | None = None,
    ) -> np.ndarray:
        """取效果或探测数据。

        Args:
            path: 完整信号路径；`None` 表示该空间的全部列。
            index: 非标量信号最后一维的索引；标量信号忽略。
            time_range: `(起, 止)` 时间区间，闭区间，单位秒。
            batch_id: 批次索引；`None` 表示不按批次过滤。

        Returns:
            形状 `(记录数, 维度)` 的数组；对标量信号使用 `index` 时为一维。
        """
        return self._get_data("effect", path, index, time_range, batch_id=batch_id)

    # ------------------------------------------------------------------
    # Meta properties
    # ------------------------------------------------------------------

    @property
    def metadata(self) -> JsonObject:
        """从 JSON 加载的完整元数据字典。"""
        return self._metadata

    @property
    def columns(self) -> list[str]:
        """元数据中记录的列名列表。"""
        columns = self._metadata.get("columns", [])
        if isinstance(columns, list):
            return [str(column) for column in columns]
        return []

    @property
    def total_records(self) -> int:
        """记录总数。"""
        total_records = self._metadata.get("total_records", 0)
        return int(total_records) if isinstance(total_records, int | float) else 0

    @property
    def timestamp(self) -> str | None:
        """最初记录时的时间戳。"""
        timestamp = self._metadata.get("timestamp")
        return str(timestamp) if timestamp is not None else None

    @property
    def save_timestamp(self) -> str | None:
        """数据保存时的时间戳。"""
        save_timestamp = self._metadata.get("save_timestamp")
        return str(save_timestamp) if save_timestamp is not None else None

    @property
    def batches(self) -> list[int]:
        """数据中出现过的批次索引，升序排列。"""
        return sorted(self._df["batch"].unique().to_list())

    @property
    def time_range(self) -> tuple[float, float]:
        """数据中的最小与最大仿真时间，单位秒。"""
        return (
            float(self._df["time"].min()),  # type: ignore[arg-type]
            float(self._df["time"].max()),  # type: ignore[arg-type]
        )

    @property
    def compiled_model_info(self) -> JsonObject:
        """已保存的编译模型元数据；不存在时为空字典。"""
        info = self._metadata.get("compiled_model", {})
        return info if isinstance(info, dict) else {}

    @property
    def dataframe(self) -> pl.DataFrame:
        """底层原始 Polars DataFrame。"""
        return self._df

    @property
    def model(self) -> RuntimeInstance | BatchModel | None:
        """用于路径解析的已编译模型。"""
        return self._model
