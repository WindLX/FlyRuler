"""模型资产所有权与载荷引用；不持有声明期全局数组。"""

from __future__ import annotations

import hashlib
import re
from collections.abc import Callable, Iterator, Mapping
from typing import Literal, NotRequired, TypedDict, cast

import numpy as np
from numpy.typing import NDArray

__all__ = ["SourceAssets", "AssetArrays"]


type AssetArrays = Mapping[str, NDArray[np.generic]]
type _PayloadMode = Literal["inline", "external", "metadata"]


class _PayloadRef(TypedDict):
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


class _PayloadValues:
    """数值载荷引用的无状态遍历与解析。

    容器递归放在这里，因为每个使用方都必须对「什么构成载荷引用」达成一致。
    core 的其余部分只会看到普通 Python 值或有类型的引用，不会直接访问底层
    字典。
    """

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

    def is_external(self, value: object) -> bool:
        """是否需要从 NPZ 加载；inline 也有身份，但没有旁路文件。"""
        return (
            self.is_ref(value)
            and cast(_PayloadRef, value)["__flyruler_payload__"] == "external_array"
        )

    def resolve(
        self, value: object, *, assets: Mapping[str, NDArray[np.generic]] | None = None
    ) -> object:
        """把嵌套的载荷引用替换为显式资产中的 ndarray。

        Args:
            value: 任意嵌套值。
            assets: 显式恢复的数据所有者；None 仅允许 inline 引用。

        Returns:
            引用已替换为 ndarray 的等价值。

        Raises:
            KeyError: 引用的载荷未注册。
        """
        if self.is_ref(value):
            ref = cast(_PayloadRef, value)
            if ref["__flyruler_payload__"] == "inline_array":
                return np.asarray(ref["values"], dtype=ref["dtype"]).reshape(
                    ref["shape"]
                )
            key = ref["asset_key"]
            arrays = {} if assets is None else assets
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

    def references(self, value: object) -> dict[str, _PayloadRef]:
        """收集 inline/external 身份而不读取数组；清单与部署共用。"""
        references: dict[str, _PayloadRef] = {}
        pending = [value]
        while pending:
            item = pending.pop()
            if self.is_ref(item):
                ref = cast(_PayloadRef, item)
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
        source = {} if assets is None else assets
        pending = [value]
        while pending:
            item = pending.pop()
            if self.is_external(item):
                ref = cast(_PayloadRef, item)
                key = ref["asset_key"]
                if key not in source:
                    raise KeyError(f"Payload asset {key!r} is not registered")
                arrays[key] = source[key]
            elif isinstance(item, Mapping):
                pending.extend(item.values())
            elif isinstance(item, list | tuple):
                pending.extend(item)
        return arrays

    def keys(self, value: object) -> frozenset[str]:
        """只收集引用身份，不解析数值；供 native 恢复默认值选择性加载。"""
        keys: set[str] = set()
        pending = [value]
        while pending:
            item = pending.pop()
            if self.is_external(item):
                keys.add(cast(_PayloadRef, item)["asset_key"])
            elif isinstance(item, Mapping):
                pending.extend(item.values())
            elif isinstance(item, list | tuple):
                pending.extend(item)
        return frozenset(keys)

    def for_json(self, value: object, *, mode: _PayloadMode = "external") -> object:
        """把嵌套引用转换为内联值或轻量 JSON 摘要。

        Args:
            value: 任意嵌套值。
            mode: 序列化模式，默认 "external"。

        Returns:
            转换后的 JSON 安全值。
        """
        if self.is_ref(value):
            ref = cast(_PayloadRef, value)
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
    """拥有与调用方隔离、底层存储不可写的模型数组快照。

    Args:
        source: 本次声明或恢复提供的资产映射，不保留可写别名。
    """

    def __init__(self, source: AssetArrays) -> None:
        """复制源映射，将每个数组转为不可写底层存储。

        Args:
            source: 数值资产映射；不保留调用方的可写数组别名。
        """
        self._read: Callable[[str], NDArray[np.generic]] | None = None
        self._arrays = {
            key: np.frombuffer(value.tobytes(order="C"), dtype=value.dtype).reshape(
                value.shape
            )
            for key, value in source.items()
        }

        self._keys = tuple(self._arrays)

    @classmethod
    def _from_loader(
        cls, keys: tuple[str, ...], read: Callable[[str], NDArray[np.generic]]
    ) -> SourceAssets:
        """接收归档层的只读加载能力，不在模型层执行文件操作。"""
        result = cls({})
        result._keys = keys
        result._read = read
        return result

    def __len__(self) -> int:
        """返回声明的资产键数，不为计数触发延迟数组加载。"""
        return len(self._keys)

    def __iter__(self) -> Iterator[str]:
        """按固定键顺序遍历资产身份，不读取数组载荷。"""
        return iter(self._keys)

    def __getitem__(self, key: str) -> NDArray[np.generic]:
        """按键惰性读取并建立只读字节所有权，返回独立视图以隔离数组形状修改。"""
        if key not in self._keys:
            raise KeyError(key)
        if key not in self._arrays:
            if self._read is None:
                raise KeyError(key)
            value = self._read(key)
            self._arrays[key] = np.frombuffer(
                value.tobytes(order="C"), dtype=value.dtype
            ).reshape(value.shape)
        return self._arrays[key].view()


_PAYLOADS = _PayloadValues()
"""无状态载荷编解码操作；外置引用必须显式提供资产。"""


def _encode_array(
    array: NDArray[np.generic], *, kind: str, path: str, role: str, external: bool
) -> _PayloadRef:
    """为既有数组生成内容引用；数组所有权由调用阶段管理。"""
    digest = hashlib.sha256()
    digest.update(str(array.dtype).encode())
    digest.update(repr(tuple(array.shape)).encode())
    digest.update(array.tobytes())
    checksum = digest.hexdigest()
    safe_path = re.sub(r"[^a-zA-Z0-9_]+", "_", path).strip("_") or "payload"
    safe_role = re.sub(r"[^a-zA-Z0-9_]+", "_", role).strip("_") or "payload"
    asset_key = f"{safe_path}__{safe_role}__{checksum[:12]}"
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
