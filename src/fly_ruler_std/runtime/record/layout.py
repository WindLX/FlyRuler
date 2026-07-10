from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import TypeVar, cast

import numpy as np
from fly_ruler_core import CompiledModel, VariableInfo, VariableView

from .types import ArrayLike, RecordArray, RecordKind, RecordRow, RecordValue

ArrayT = TypeVar("ArrayT")


@dataclass(frozen=True)
class RecordSample:
    batch_idx: int
    step: int
    time: float
    values: Mapping[RecordKind, RecordArray]


def normalize_record_value(
    model: CompiledModel[ArrayT],
    kind: RecordKind,
    value: RecordValue,
) -> RecordArray | None:
    if value is None:
        return None
    if isinstance(value, Mapping):
        values = cast(Mapping[str, ArrayLike], value)
        if kind == "x":
            return _build_with_space(model.x, values)
        if kind == "xd":
            return _build_with_space(model.xd, values)
        if kind == "u":
            return _build_with_space(model.u, values)
        if kind == "p":
            return _build_with_space(model.p, values)

        if kind == "y":
            layout_rows = model.y.layout_rows()
            flat = np.zeros(sum(int(row["size"]) for row in layout_rows), dtype=float)
            path_values = _resolve_mapping_values(model.y, values)
            for row in layout_rows:
                path = str(row["path"])
                if path not in path_values:
                    continue
                start = int(row["start"])
                size = int(row["size"])
                flat[start : start + size] = _flatten_value(path_values[path])[:size]
            return flat

        flat = np.zeros(
            sum(int(size) for _path, _start, size, _shape in model.plan.effect_layout),
            dtype=float,
        )
        path_values = _resolve_mapping_values(model.effects, values)
        for path, start, size, _shape in model.plan.effect_layout:
            path_str = str(path)
            if path_str not in path_values:
                continue
            start_i = int(start)
            size_i = int(size)
            flat[start_i : start_i + size_i] = _flatten_value(path_values[path_str])[
                :size_i
            ]
        return flat
    return np.asarray(value, dtype=float).reshape(-1).copy()


def prefixed_columns(
    model: CompiledModel[ArrayT],
    active_kinds: Iterable[RecordKind],
    cache: dict[RecordKind, list[str]],
) -> list[str]:
    columns = ["batch", "step", "time"]
    for kind in ordered_kinds(active_kinds):
        columns.extend(f"{kind}:{name}" for name in column_names(model, kind, cache))
    return columns


def row_from_sample(
    model: CompiledModel[ArrayT],
    sample: RecordSample,
    active_kinds: Iterable[RecordKind],
    cache: dict[RecordKind, list[str]],
) -> RecordRow:
    row: RecordRow = {
        "batch": sample.batch_idx,
        "step": sample.step,
        "time": sample.time,
    }
    for kind in ordered_kinds(active_kinds):
        flat = sample.values.get(kind)
        for index, name in enumerate(column_names(model, kind, cache)):
            key = f"{kind}:{name}"
            row[key] = (
                None if flat is None or index >= flat.size else float(flat[index])
            )
    return row


def columnar_data(
    model: CompiledModel[ArrayT],
    samples: Sequence[RecordSample],
    active_kinds: Iterable[RecordKind],
    cache: dict[RecordKind, list[str]],
) -> dict[str, list[int] | list[float] | list[float | None]]:
    data: dict[str, list[int] | list[float] | list[float | None]] = {
        "batch": [sample.batch_idx for sample in samples],
        "step": [sample.step for sample in samples],
        "time": [sample.time for sample in samples],
    }
    for kind in ordered_kinds(active_kinds):
        names = column_names(model, kind, cache)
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


def column_names(
    model: CompiledModel[ArrayT],
    kind: RecordKind,
    cache: dict[RecordKind, list[str]],
) -> list[str]:
    if kind not in cache:
        names: list[str] = []
        if kind == "effect":
            for path, _start, _size, shape in model.plan.effect_layout:
                _expand_name_by_shape(
                    names,
                    str(path),
                    tuple(int(dim) for dim in shape),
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


def ordered_kinds(active_kinds: Iterable[RecordKind]) -> list[RecordKind]:
    active = set(active_kinds)
    return [kind for kind in ("x", "xd", "y", "u", "p", "effect") if kind in active]


def _build_with_space(
    space: VariableView[ArrayT],
    values: Mapping[str, ArrayLike],
) -> RecordArray:
    # Core accepts VariableInfo keys too; record mappings intentionally expose
    # only string path/name keys.
    built = space.build(cast(Mapping[str | VariableInfo, object], values))
    return np.asarray(built, dtype=np.float64).reshape(-1).copy()


def _resolve_mapping_values(
    space: VariableView[ArrayT],
    values: Mapping[str, ArrayLike],
) -> dict[str, ArrayLike]:
    path_values: dict[str, ArrayLike] = {}
    for key, value in values.items():
        try:
            paths = space.resolve(key)
        except KeyError:
            paths = [key]
        for path in paths:
            path_values[path] = value
    return path_values


def _flatten_value(value: ArrayLike) -> np.ndarray:
    array = np.asarray(value, dtype=float)
    return array.ravel(order="F") if array.ndim == 2 else array.ravel()


def _expand_name_by_shape(names: list[str], key: str, shape: tuple[int, ...]) -> None:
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
