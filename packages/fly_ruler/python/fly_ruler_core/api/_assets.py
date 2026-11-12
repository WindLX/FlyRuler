"""声明作用域拥有的数值收集器与 Rust 字面量入口。"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Generator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar

import numpy as np

from fly_ruler_core.model.assets import (
    _PAYLOADS,
    SourceAssets,
    _PayloadRef,
    _PayloadValues,
)


class _PayloadCollector(_PayloadValues):
    """仅在一次顶层声明期间拥有外置数组。"""

    def __init__(self, externalize_threshold: int) -> None:
        self._externalize_threshold = externalize_threshold
        self._arrays: dict[str, np.ndarray] = {}

    def externalize(
        self,
        value: object,
        *,
        kind: str,
        path: str,
        role: str,
        threshold: int | None = None,
    ) -> object:
        """登记数组快照，按策略返回 inline/external 引用。

        Args:
            value: 待处理的声明值。
            kind: 声明种类。
            path: 声明路径。
            role: 声明角色。
            threshold: 内部显式元素数上限；None 使用本次声明固定的阈值。

        Returns:
            数值数组引用，或非数组的原始值。
        """
        if self.is_ref(value):
            return value
        if isinstance(value, str | bytes | bytearray):
            return value
        try:
            candidate = np.asarray(value)
        except (TypeError, ValueError):
            return value
        if candidate.ndim == 0 or candidate.dtype.kind not in {"b", "i", "u", "f", "c"}:
            return value
        limit = self._externalize_threshold if threshold is None else threshold
        array = np.array(candidate, copy=True, order="C")
        digest = hashlib.sha256()
        digest.update(str(array.dtype).encode())
        digest.update(repr(tuple(array.shape)).encode())
        digest.update(array.tobytes())
        checksum = digest.hexdigest()
        safe_path = re.sub(r"[^a-zA-Z0-9_]+", "_", path).strip("_") or "payload"
        safe_role = re.sub(r"[^a-zA-Z0-9_]+", "_", role).strip("_") or "payload"
        asset_key = f"{safe_path}__{safe_role}__{checksum[:12]}"
        external = array.size > limit
        if external:
            array.setflags(write=False)
            self._arrays[asset_key] = array
        ref = _PayloadRef(
            __flyruler_payload__="external_array" if external else "inline_array",
            kind=kind,
            path=path,
            role=role,
            asset_key=asset_key,
            shape=[int(item) for item in array.shape],
            dtype=str(array.dtype),
            size=int(array.size),
            checksum=checksum,
        )
        if not external:
            ref["values"] = array.tolist()
        return ref

    def snapshot(self, schema: object) -> SourceAssets:
        """只移交封口 IR 实际引用的资产，丢弃未使用的临时常量。"""
        return SourceAssets(_PAYLOADS.collect(schema, assets=self._arrays))


_COLLECTOR: ContextVar[_PayloadCollector | None] = ContextVar(
    "flyruler_declaration_assets", default=None
)


@contextmanager
def _collect_assets(externalize_threshold: int) -> Generator[_PayloadCollector]:
    """建立独立声明收集作用域，异常时同样释放所有权。"""
    collector = _PayloadCollector(externalize_threshold)
    token = _COLLECTOR.set(collector)
    try:
        yield collector
    finally:
        _COLLECTOR.reset(token)


def _externalize(value: object, *, kind: str, path: str, role: str) -> object:
    """在声明内收集快照；作用域外常量自包含，不借用全局数组。"""
    collector = _COLLECTOR.get()
    if collector is not None:
        return collector.externalize(value, kind=kind, path=path, role=role)
    # 外部 Signal 可在稍后的任意声明复用，因此其数值必须随表达式携带。
    return _PayloadCollector(np.iinfo(np.intp).max).externalize(
        value, kind=kind, path=path, role=role
    )


def _literal_payload(value: object) -> object:
    """FFI 的数值操作数入口；不借用 builder，允许方程登记与作用域外常量。"""
    if value is None or isinstance(value, str | bytes | bool | int | float | Mapping):
        return value
    try:
        array = np.asarray(value)
    except (TypeError, ValueError):
        return value
    if array.dtype.kind == "c":
        raise TypeError("FlyRuler numeric literals require real or boolean data")
    return _externalize(array, kind="constant", path="literal", role="values")
