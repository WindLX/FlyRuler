"""记录样本布局与 parquet 列命名工具。

本模块把用户传入的数组或路径映射规范化为按变量空间顺序排列的扁平
`float64` 向量，并生成记录器与实时绘图共享的列名与列式数据。
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import TypeVar, cast

import numpy as np
from fly_ruler_core.model.description import VariableInfo
from fly_ruler_core.runtime import (
    BatchModel,
    BatchVariableView,
    BuildValue,
    RuntimeInstance,
    VariableView,
)

from .types import ArrayLike, RecordArray, RecordKind, RecordValue

ArrayT = TypeVar("ArrayT")
"""后端数组类型变量，用于泛型记录接口。"""


@dataclass(frozen=True)
class RecordSample:
    """一次记录调用的样本，含批次、步数与各变量空间的扁平值。"""

    batch_idx: int
    """批次索引，用于区分并行轨迹。"""

    step: int
    """仿真步数索引。"""

    time: float
    """仿真时间，单位秒。"""

    values: Mapping[RecordKind, RecordArray]
    """变量空间类别到扁平 `float64` 数组的映射，仅含本次提供的类别。"""


def _normalize_record_value(
    model: RuntimeInstance[ArrayT] | BatchModel[ArrayT],
    kind: RecordKind,
    value: RecordValue,
) -> RecordArray | None:
    """把单个记录值规范化为该变量空间的扁平 `float64` 向量。

    Args:
        model: 提供变量空间布局与后端转换的已编译模型。
        kind: 变量空间类别，取 `x`、`xd`、`y`、`u`、`p` 或 `effect`。
        value: 用户传入的数组、序列或路径映射；`None` 表示本次不记录。

    Returns:
        按该空间规范顺序排列的一维 `float64` 数组；`value` 为 `None` 时返回
        `None`。
    """
    if value is None:
        return None
    if isinstance(value, Mapping):
        values = cast(Mapping[str, ArrayLike], value)
        if kind == "x":
            return _build_with_space(model, model.x, values)
        if kind == "xd":
            return _build_with_space(model, model.xd, values)
        if kind == "u":
            return _build_with_space(model, model.u, values)
        if kind == "p":
            return _build_with_space(model, model.p, values)

        if kind == "y":
            infos = model.y.infos
            flat = np.zeros(sum(info.size for info in infos), dtype=float)
            path_values = _resolve_mapping_values(model.y, values)
            for info in infos:
                path = info.path
                if path not in path_values:
                    continue
                start = info.start
                size = info.size
                flat[start : start + size] = _flatten_value(path_values[path])[:size]
            return flat

        flat = np.zeros(
            model.effects.total_size,
            dtype=float,
        )
        path_values = _resolve_mapping_values(model.effects, values)
        for info in model.effects.infos:
            path_str = info.path
            if path_str not in path_values:
                continue
            flat[info.slice] = _flatten_value(path_values[path_str])[: info.size]
        return flat
    return model.to_numpy(value).reshape(-1)


def _columnar_data(
    model: RuntimeInstance[ArrayT] | BatchModel[ArrayT],
    samples: Sequence[RecordSample],
    active_kinds: Iterable[RecordKind],
    cache: dict[RecordKind, list[str]],
) -> dict[str, list[int] | list[float] | list[float | None]]:
    """把记录样本按列组织成 parquet 表格数据。

    列名形如 `{kind}:{name}`，其中 `name` 来自 `column_names`；前三列固定为
    `batch`、`step` 与 `time`。某个样本缺失某类别时以 `None` 占位。

    Args:
        model: 提供变量空间布局与列名的已编译模型。
        samples: 按记录顺序排列的样本序列。
        active_kinds: 需要输出的变量空间类别集合。
        cache: 类别到列名列表的缓存，避免重复展开。

    Returns:
        列名到整列数据的映射，数值列元素为 `float` 或 `None`。
    """
    data: dict[str, list[int] | list[float] | list[float | None]] = {
        "batch": [sample.batch_idx for sample in samples],
        "step": [sample.step for sample in samples],
        "time": [sample.time for sample in samples],
    }
    for kind in _ordered_kinds(active_kinds):
        names = _column_names(model, kind, cache)
        values_by_column: list[list[float | None]] = [[] for _ in names]
        for sample in samples:
            flat = sample.values.get(kind)
            for index, values in enumerate(values_by_column):
                values.append(
                    None if flat is None or index >= flat.size else float(flat[index])
                )
        for name, values in zip(names, values_by_column, strict=True):
            data[f"{kind}:{name}"] = values
    return data


def _column_names(
    model: RuntimeInstance[ArrayT] | BatchModel[ArrayT],
    kind: RecordKind,
    cache: dict[RecordKind, list[str]],
) -> list[str]:
    """返回某变量空间展开后的列名列表。

    标量用变量名本身；向量与矩阵按 `name[i]` 或 `name[i,j]` 逐元素展开，效果
    变量按 `effect_layout` 的形状展开。结果写入 `cache` 复用。

    Args:
        model: 提供变量空间布局与效果布局的已编译模型。
        kind: 变量空间类别。
        cache: 类别到列名列表的缓存。

    Returns:
        与扁平向量顺序一致的列名列表。
    """
    if kind not in cache:
        names: list[str] = []
        if kind == "effect":
            for info in model.effects.infos:
                _expand_name_by_shape(
                    names,
                    info.path,
                    info.dim,
                )
        else:
            if kind == "x":
                infos = model.x.infos
            elif kind == "xd":
                infos = model.xd.infos
            elif kind == "y":
                infos = model.y.infos
            elif kind == "u":
                infos = model.u.infos
            else:
                infos = model.p.infos
            for info in infos:
                _expand_name_by_shape(names, info.name, tuple(info.dim))
        cache[kind] = names
    return cache[kind]


def _ordered_kinds(active_kinds: Iterable[RecordKind]) -> list[RecordKind]:
    """按固定记录顺序筛选变量空间类别。

    Args:
        active_kinds: 候选变量空间类别。

    Returns:
        按 `x`、`xd`、`y`、`u`、`p`、`effect` 排序后的类别列表，仅含候选中出现
        的类别。
    """
    active = set(active_kinds)
    return [kind for kind in ("x", "xd", "y", "u", "p", "effect") if kind in active]


def _build_with_space(
    model: RuntimeInstance[ArrayT] | BatchModel[ArrayT],
    space: VariableView[ArrayT] | BatchVariableView[ArrayT],
    values: Mapping[str, ArrayLike],
) -> RecordArray:
    # Core accepts VariableInfo keys too; record mappings intentionally expose
    # only string path/name keys.
    """按变量空间解析键并构造后端向量，再在记录边界转换成宿主数组。"""
    if isinstance(space, BatchVariableView):
        # record() represents one trajectory row, not a full native batch call.
        # Use the same layout and per-instance defaults without broadcasting the row.
        default_row = model.to_numpy(space.build())[0]
        row_space = VariableView(
            kind=space.kind,
            infos=space.infos,
            total_size=space.total_size,
            backend=model.backend.runtime_factory(),
            defaults={
                info.path: default_row[info.slice].reshape(info.dim)
                for info in space.infos
            },
        )
        built = row_space.build(
            cast(Mapping[str | VariableInfo, BuildValue[ArrayT]], values)
        )
    else:
        built = space.build(
            cast(Mapping[str | VariableInfo, BuildValue[ArrayT]], values)
        )
    return model.to_numpy(built).reshape(-1)


def _resolve_mapping_values(
    space: VariableView[ArrayT] | BatchVariableView[ArrayT],
    values: Mapping[str, ArrayLike],
) -> dict[str, ArrayLike]:
    """把记录字典的短名或完整路径解析为唯一规范路径，拒绝未知或歧义键。"""
    path_values: dict[str, ArrayLike] = {}
    for key, value in values.items():
        try:
            paths = space.resolve(key)
        except KeyError:
            paths = [key]
        for path in paths:
            path_values[path] = value
    return path_values


def _flatten_value(value: ArrayLike) -> RecordArray:
    # Record mappings follow the same row-major public ABI as RuntimeInstance.
    # CasADi's internal column-major storage is handled before this host-side
    # boundary and must not leak into parquet/live-plot column ordering.
    """把宿主记录值按公开 ABI 的行主序展平；不沿用 CasADi 内部列主序。"""
    return np.array(value, dtype=np.float64, order="C", copy=True).reshape(-1)


def _expand_name_by_shape(names: list[str], key: str, shape: tuple[int, ...]) -> None:
    """按标量、向量或矩阵的行主序追加列名，索引与记录值展平顺序一致。"""
    if len(shape) == 0 or (len(shape) == 1 and shape[0] == 1):
        names.append(key)
        return
    if len(shape) == 1:
        names.extend(f"{key}[{i}]" for i in range(shape[0]))
        return
    if len(shape) == 2:
        names.extend(
            f"{key}[{i},{j}]" for i in range(shape[0]) for j in range(shape[1])
        )
        return
    total = 1
    for dim in shape:
        total *= dim
    names.extend(f"{key}[{i}]" for i in range(total))
