"""进程内对大体积数值声明载荷的所有权管理。

Rust 持有 FlyRuler 的结构化 IR，但大体积参数默认值与查表数据刻意不复制进
该 IR。声明边界会把元素数大于 `DEFAULT_EXTERNALIZE_THRESHOLD` 的数组替换
为紧凑的 `PayloadRef`；本模块保留连续的 ndarray，直到系统 artifact 把它
一次性写入 `assets.npz`。

生命周期集中由 `PayloadRegistry` 管理，声明侧为
declaration -> externalize -> compact SystemIR -> collect -> assets.npz，
恢复侧为 artifact restore -> load -> resolve -> runtime/codegen。

`PAYLOADS` 是进程内状态，不是用户缓存。持久化归属属于系统 artifact，
新进程只有在 artifact 存储校验过 NPZ 校验和之后才会重建该注册表。
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Literal, TypedDict, cast

import numpy as np

type PayloadMode = Literal["inline", "external", "metadata"]
"""载荷序列化模式字面量。"""
DEFAULT_EXTERNALIZE_THRESHOLD = 1024
"""数组元素数超过该值时外置为载荷引用。"""


class PayloadRef(TypedDict):
    """单个外置 ndarray 的 JSON 安全标识与形状元数据。"""

    __flyruler_payload__: Literal["external_array"]
    """固定标记，用于识别载荷引用。"""
    kind: str
    """声明种类。"""
    path: str
    """声明路径。"""
    role: str
    """声明角色。"""
    asset_key: str
    """载荷在注册表与 NPZ 中的键。"""
    shape: list[int]
    """数组形状。"""
    dtype: str
    """数组元素类型。"""
    size: int
    """数组元素数量。"""
    checksum: str
    """数组内容的 sha256 校验和。"""


class PayloadRegistry:
    """在声明、代码生成与 artifact 恢复之间持有 ndarray 载荷。

    容器递归放在这里，因为每个使用方都必须对「什么构成载荷引用」达成一致。
    core 的其余部分只会看到普通 Python 值或有类型的引用，不会直接访问底层
    字典。
    """

    def __init__(self) -> None:
        """创建空的载荷注册表。"""
        self._arrays: dict[str, np.ndarray] = {}
        """载荷键到连续 ndarray 的映射。"""

    def is_ref(self, value: object) -> bool:
        """判断值是否为载荷引用。

        Args:
            value: 待判断的值。

        Returns:
            值是载荷引用时为 True。
        """
        return (
            isinstance(value, Mapping)
            and value.get("__flyruler_payload__") == "external_array"
        )

    def externalize(
        self,
        value: object,
        *,
        kind: str,
        path: str,
        role: str,
        threshold: int = DEFAULT_EXTERNALIZE_THRESHOLD,
    ) -> object:
        """返回内联列表，或登记大体积连续数值数组。

        Args:
            value: 待处理的声明值。
            kind: 声明种类。
            path: 声明路径。
            role: 声明角色。
            threshold: 元素数上限，默认 `DEFAULT_EXTERNALIZE_THRESHOLD`。

        Returns:
            内联列表、原始值或载荷引用。
        """
        if isinstance(value, str | bytes | bytearray):
            return value
        try:
            candidate = np.asarray(value)
        except (TypeError, ValueError):
            return value
        if candidate.ndim == 0 or candidate.dtype.kind not in {"b", "i", "u", "f", "c"}:
            return value
        if candidate.size <= threshold:
            return candidate.tolist()

        array = np.ascontiguousarray(candidate)
        digest = hashlib.sha256()
        digest.update(str(array.dtype).encode())
        digest.update(repr(tuple(array.shape)).encode())
        digest.update(array.tobytes())
        checksum = digest.hexdigest()
        safe_path = re.sub(r"[^a-zA-Z0-9_]+", "_", path).strip("_") or "payload"
        safe_role = re.sub(r"[^a-zA-Z0-9_]+", "_", role).strip("_") or "payload"
        asset_key = f"{safe_path}__{safe_role}__{checksum[:12]}"
        self._arrays[asset_key] = array
        return PayloadRef(
            __flyruler_payload__="external_array",
            kind=kind,
            path=path,
            role=role,
            asset_key=asset_key,
            shape=[int(item) for item in array.shape],
            dtype=str(array.dtype),
            size=int(array.size),
            checksum=checksum,
        )

    def resolve(self, value: object) -> object:
        """把嵌套的载荷引用替换为进程持有的 ndarray。

        Args:
            value: 任意嵌套值。

        Returns:
            引用已替换为 ndarray 的等价值。

        Raises:
            KeyError: 引用的载荷未注册。
        """
        if self.is_ref(value):
            ref = cast(PayloadRef, value)
            key = ref["asset_key"]
            if key not in self._arrays:
                raise KeyError(f"Payload asset {key!r} is not registered")
            return self._arrays[key]
        if isinstance(value, Mapping):
            return {key: self.resolve(item) for key, item in value.items()}
        if isinstance(value, list):
            return [self.resolve(item) for item in value]
        if isinstance(value, tuple):
            return tuple(self.resolve(item) for item in value)
        return value

    def collect(self, value: object) -> dict[str, np.ndarray]:
        """收集任意嵌套值引用到的唯一数组。

        Args:
            value: 任意嵌套值。

        Returns:
            载荷键到 ndarray 的映射。

        Raises:
            KeyError: 引用的载荷未注册。
        """
        arrays: dict[str, np.ndarray] = {}
        pending = [value]
        while pending:
            item = pending.pop()
            if self.is_ref(item):
                ref = cast(PayloadRef, item)
                key = ref["asset_key"]
                if key not in self._arrays:
                    raise KeyError(f"Payload asset {key!r} is not registered")
                arrays[key] = self._arrays[key]
            elif isinstance(item, Mapping):
                pending.extend(item.values())
            elif isinstance(item, list | tuple):
                pending.extend(item)
        return arrays

    def save(self, path: str | Path, arrays: Mapping[str, np.ndarray]) -> None:
        """写入收集载荷的唯一持久 NPZ 表示。

        Args:
            path: 目标 NPZ 路径。
            arrays: 载荷键到 ndarray 的映射。
        """
        if not arrays:
            return
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        save = cast(Callable[..., None], np.savez_compressed)
        save(target, **dict(arrays))

    def load(self, path: str | Path) -> None:
        """从已校验的系统 artifact 注册数组。

        Args:
            path: 系统 artifact 的 NPZ 路径。
        """
        with np.load(Path(path), allow_pickle=False) as archive:
            for key in archive.files:
                self._arrays[key] = np.ascontiguousarray(archive[key])

    def for_json(self, value: object, *, mode: PayloadMode = "external") -> object:
        """把嵌套引用转换为内联值或轻量 JSON 摘要。

        Args:
            value: 任意嵌套值。
            mode: 序列化模式，默认 "external"。

        Returns:
            转换后的 JSON 安全值。
        """
        if self.is_ref(value):
            ref = cast(PayloadRef, value)
            if mode == "inline":
                return cast(np.ndarray, self.resolve(ref)).tolist()
            summary: dict[str, object] = {
                **ref,
                "summary": (
                    f"external array {ref['dtype']}{ref['shape']} "
                    f"-> assets:{ref['asset_key']}"
                ),
            }
            if mode == "metadata":
                summary.pop("asset_key")
            return summary
        if isinstance(value, Mapping):
            return {key: self.for_json(item, mode=mode) for key, item in value.items()}
        if isinstance(value, list | tuple):
            return [self.for_json(item, mode=mode) for item in value]
        return value


PAYLOADS = PayloadRegistry()
"""进程级载荷注册表。"""
