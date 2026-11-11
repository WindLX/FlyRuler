"""数值资产的声明入口、身份与存储策略。

默认值、资源准备和 FFI 数值操作数共用 PayloadRegistry。每个数组先保存快照
和类型/shape/角色/内容身份，再按 PayloadPolicy 选择 inline 或 external 编码。
小数组随引用保存数值，大数组在系统 artifact 发布时写入 assets.npz。

AssetManifest 从 Rust 计划选取引用，归档保留所有源资产；native 只派生活固定
数组的布局，默认值继续初始化可变 p/x/xd。PAYLOADS 不维护平行的建模图。
"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Generator, Iterator, Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, NotRequired, TypedDict, cast

import numpy as np
from numpy.typing import NDArray

from fly_ruler_core._filesystem import filesystem_path

type AssetArrays = Mapping[str, NDArray[np.generic]]


type PayloadMode = Literal["inline", "external", "metadata"]
"""载荷序列化模式字面量。"""
DEFAULT_EXTERNALIZE_THRESHOLD = 1024
"""数组元素数超过该值时外置为载荷引用。"""


@dataclass(frozen=True)
class PayloadPolicy:
    """数值声明的存储策略；不改变数组角色或 native 资源绑定。

    Args:
        externalize_threshold: 单个物理数组的元素数上限；严格超过才写 NPZ。
    """

    externalize_threshold: int = DEFAULT_EXTERNALIZE_THRESHOLD
    """单数组元素数阈值，默认 1024；0 表示所有非空数值数组外置。"""

    def __post_init__(self) -> None:
        """检查阈值是非负整数。"""
        if (
            type(self.externalize_threshold) is not int
            or self.externalize_threshold < 0
        ):
            raise ValueError("externalize_threshold must be a non-negative integer")


_DEFAULT_POLICY = PayloadPolicy()
_PAYLOAD_POLICY: ContextVar[PayloadPolicy] = ContextVar(
    "flyruler_payload_policy", default=_DEFAULT_POLICY
)


@contextmanager
def payload_policy(policy: PayloadPolicy) -> Generator[None]:
    """在创建常量与构建模型的上下文中选择存储阈值。

    Args:
        policy: 不可变的存储策略；不改变资源数学语义。

    Returns:
        用于 ``with`` 的上下文管理器，退出时恢复外层策略。

    Yields:
        无返回值；在上下文内调用原有数值声明和 ``System.build``。
    """
    token = _PAYLOAD_POLICY.set(policy)
    try:
        yield
    finally:
        _PAYLOAD_POLICY.reset(token)


class PayloadRef(TypedDict):
    """数值数组的 JSON 安全身份及 inline/external 编码。"""

    __flyruler_payload__: Literal["external_array", "inline_array"]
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
    values: NotRequired[object]
    """小数组的 JSON 数值；外置数组没有此字段。"""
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
        return isinstance(value, Mapping) and value.get("__flyruler_payload__") in (
            "external_array",
            "inline_array",
        )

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
            threshold: 内部显式元素数上限；None 使用当前 PayloadPolicy。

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
        limit = (
            _PAYLOAD_POLICY.get().externalize_threshold
            if threshold is None
            else threshold
        )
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
        ref = PayloadRef(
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

    def is_external(self, value: object) -> bool:
        """是否需要从 NPZ 加载；inline 也有身份，但没有旁路文件。"""
        return (
            self.is_ref(value)
            and cast(PayloadRef, value)["__flyruler_payload__"] == "external_array"
        )

    def resolve(
        self, value: object, *, assets: Mapping[str, NDArray[np.generic]] | None = None
    ) -> object:
        """把嵌套的载荷引用替换为进程持有的 ndarray。

        Args:
            value: 任意嵌套值。
            assets: 显式恢复的数据所有者；None 使用注册表。

        Returns:
            引用已替换为 ndarray 的等价值。

        Raises:
            KeyError: 引用的载荷未注册。
        """
        if self.is_ref(value):
            ref = cast(PayloadRef, value)
            if ref["__flyruler_payload__"] == "inline_array":
                return np.asarray(ref["values"], dtype=ref["dtype"]).reshape(
                    ref["shape"]
                )
            key = ref["asset_key"]
            arrays = self._arrays if assets is None else assets
            if key not in arrays:
                raise KeyError(f"Payload asset {key!r} is not registered")
            return arrays[key]
        if isinstance(value, Mapping):
            return {
                key: self.resolve(item, assets=assets) for key, item in value.items()
            }
        if isinstance(value, list):
            return [self.resolve(item, assets=assets) for item in value]
        if isinstance(value, tuple):
            return tuple(self.resolve(item, assets=assets) for item in value)
        return value

    def references(self, value: object) -> dict[str, PayloadRef]:
        """收集 inline/external 身份而不读取数组；清单与部署共用。"""
        references: dict[str, PayloadRef] = {}
        pending = [value]
        while pending:
            item = pending.pop()
            if self.is_ref(item):
                ref = cast(PayloadRef, item)
                key = ref["asset_key"]
                if key not in references or self.is_external(ref):
                    references[key] = ref
            elif isinstance(item, Mapping):
                pending.extend(item.values())
            elif isinstance(item, list | tuple):
                pending.extend(item)
        return references

    def collect(
        self, value: object, *, assets: Mapping[str, NDArray[np.generic]] | None = None
    ) -> dict[str, np.ndarray]:
        """收集任意嵌套值引用到的唯一数组。

        Args:
            value: 任意嵌套值。

        Returns:
            载荷键到 ndarray 的映射。

        Raises:
            KeyError: 引用的载荷未注册。
        """
        arrays: dict[str, np.ndarray] = {}
        source = self._arrays if assets is None else assets
        pending = [value]
        while pending:
            item = pending.pop()
            if self.is_external(item):
                ref = cast(PayloadRef, item)
                key = ref["asset_key"]
                if key not in source:
                    raise KeyError(f"Payload asset {key!r} is not registered")
                arrays[key] = source[key]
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
        target = filesystem_path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        save = cast(Callable[..., None], np.savez_compressed)
        save(target, **dict(arrays))

    def keys(self, value: object) -> frozenset[str]:
        """只收集引用身份，不解析数值；供 native 恢复默认值选择性加载。"""
        keys: set[str] = set()
        pending = [value]
        while pending:
            item = pending.pop()
            if self.is_external(item):
                keys.add(cast(PayloadRef, item)["asset_key"])
            elif isinstance(item, Mapping):
                pending.extend(item.values())
            elif isinstance(item, list | tuple):
                pending.extend(item)
        return frozenset(keys)

    def load(self, path: str | Path, *, keys: frozenset[str] | None = None) -> None:
        """从已校验的系统 artifact 注册数组。

        Args:
            path: 系统 artifact 的 NPZ 路径。
            keys: 只恢复这些引用；None 保留既有全量加载契约。
        """
        with np.load(filesystem_path(path), allow_pickle=False) as archive:
            for key in archive.files if keys is None else sorted(keys):
                array = np.ascontiguousarray(archive[key])
                array.setflags(write=False)
                self._arrays[key] = array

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
            if ref["__flyruler_payload__"] == "inline_array":
                if mode == "inline":
                    return cast(np.ndarray, self.resolve(ref)).tolist()
                inline: dict[str, object] = dict(ref)
                if mode == "metadata":
                    inline.pop("values")
                    inline.pop("asset_key")
                return inline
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


class SourceAssets(Mapping[str, NDArray[np.generic]]):
    """An immutable model asset owner, backed by snapshots or a validated NPZ."""

    def __init__(self, source: Mapping[str, NDArray[np.generic]] | Path) -> None:
        self._path = source if isinstance(source, Path) else None
        self._arrays: dict[str, NDArray[np.generic]] = {}
        if isinstance(source, Path):
            with np.load(filesystem_path(source), allow_pickle=False) as archive:
                self._keys = tuple(archive.files)
        else:
            for key, value in source.items():
                snapshot = np.array(value, copy=True, order="C")
                snapshot.setflags(write=False)
                self._arrays[key] = snapshot
            self._keys = tuple(self._arrays)

    def __len__(self) -> int:
        return len(self._keys)

    def __iter__(self) -> Iterator[str]:
        return iter(self._keys)

    def __getitem__(self, key: str) -> NDArray[np.generic]:
        if key not in self._keys:
            raise KeyError(key)
        if self._path is None:
            return self._arrays[key]
        with np.load(filesystem_path(self._path), allow_pickle=False) as archive:
            array = np.ascontiguousarray(archive[key])
            array.setflags(write=False)
            return array


PAYLOADS = PayloadRegistry()
"""进程级载荷注册表。"""


def normalize_default(
    value: object, *, declaration: str, dim: tuple[int, ...] | None
) -> tuple[object, tuple[int, ...]]:
    """校验三个可变空间共用的数值初值，保留显式 shape 和参数推断。"""
    from fly_ruler_core._core import PySignal

    if isinstance(value, PySignal):
        raise TypeError(
            f"{declaration} default must be a numeric constant, not a Signal"
        )
    try:
        array = np.asarray(value)
    except (TypeError, ValueError) as error:
        raise TypeError(
            f"{declaration} default must be a regular numeric array "
            "without ragged shapes"
        ) from error
    if array.dtype.kind not in "biuf":
        raise TypeError(f"{declaration} default must contain numeric values")
    if array.ndim > 2:
        raise TypeError("defaults support only scalar/vector/matrix values")
    shape = tuple(array.shape) or (1,)
    if dim is not None and shape != (dim or (1,)):
        raise ValueError(f"{declaration} default has shape {shape}, expected {dim}")
    normalized: object = array.item() if array.ndim == 0 else array
    return normalized, shape if dim is None else dim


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
    return PAYLOADS.externalize(array, kind="constant", path="literal", role="values")


__all__ = ["PayloadPolicy", "payload_policy"]
