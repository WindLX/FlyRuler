"""编译后变量空间的路径解析与扁平向量打包。

Rust 按规范存储顺序产出 `PyVariableSpacePlan.refs`，本模块把每个 ref 转换为
公开的 `VariableInfo` 并保留其精确的 `start:size` 切片。因此 build 与 read
是数据搬运而不是模式推断：路径、形状、流形表示与默认值都来自编译计划。

完整路径是身份事实源，短名称只是便利写法；当计划中出现重名时，短名称会用
所属者限定。未知或有歧义的输入在数值执行之前失败，不会被静默放进错误的切片。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Literal, TypeVar, cast, overload

import numpy as np
from numpy.typing import NDArray

from .._core import PyVariableRefPlan, PyVariableSpacePlan
from ..backend_spec import Backend
from ..basic import ManifoldType, SO3Representation
from .backend import BuildValue

ArrayT = TypeVar("ArrayT")
"""任意后端数组类型。"""

NumpyDTypeT = TypeVar("NumpyDTypeT", bound=np.generic)
"""NumPy 标量类型变量，用于标注宿主 ndarray 的 dtype。"""


@dataclass(frozen=True)
class VariableInfo:
    """一个已编译变量的用户可见元数据。

    Args:
        name: 变量短名称，重名时由所属路径限定。
        path: 变量完整路径，是唯一身份。
        kind: 变量空间类别，取自编译计划。
        dim: 声明维度，标量为单元素元组。
        unit: 物理单位，未知时为空字符串。
        description: 变量用途说明。
        default_value: 默认值或外部 payload 引用，无默认值为 `None`。
        manifold: 流形类型，非流形变量为 `None`。
        representation: SO3 状态的表示方式，非 SO3 变量为 `None`。
    """

    name: str
    """变量短名称，重名时由所属路径限定。"""

    path: str
    """变量完整路径，是唯一身份。"""

    kind: str
    """变量空间类别，取自编译计划。"""

    dim: tuple[int, ...]
    """声明维度，标量为单元素元组。"""

    unit: str
    """物理单位，未知时为空字符串。"""

    description: str
    """变量用途说明。"""

    default_value: Any | None = None
    """默认值或外部 payload 引用，无默认值为 `None`。"""

    manifold: ManifoldType | None = None
    """流形类型，非流形变量为 `None`。"""

    representation: SO3Representation | None = None
    """SO3 状态的表示方式，非 SO3 变量为 `None`。"""


@dataclass(frozen=True)
class _VariableItem:
    """内部记录，把变量元数据与其扁平切片绑在一起。"""

    info: VariableInfo
    start: int
    size: int


class VariableView[ArrayT]:
    """某个已编译扁平向量空间上的命名、后端感知视图。

    `build` 用默认值或零填充缺失的切片并按计划顺序打包；`read` 切分扁平结果
    并通过后端的行主序 ABI 转换恢复声明的形状。除所选后端操作本身要求外，
    本类不复制后端数组。
    """

    def __init__(
        self,
        *,
        plan: PyVariableSpacePlan,
        backend: Backend[ArrayT],
        defaults: Mapping[str, BuildValue[ArrayT]] | None = None,
        buildable: bool = True,
        readable: bool = True,
    ):
        """按编译计划与后端构造视图。

        Args:
            plan: 变量空间计划，提供路径、切片、流形与默认值信息。
            backend: 负责数组构造、切片与扁平化的后端实现。
            defaults: 按完整路径给出的默认值，`None` 表示没有默认值。
            buildable: 是否允许 `build` 打包该空间，默认为 `True`。
            readable: 是否允许 `read` 解析该空间，默认为 `True`。
        """
        self.kind = plan.kind
        """变量空间类别，取自编译计划。"""
        self.total_size = plan.total_size
        """该空间的标量总数。"""
        self._backend = backend
        self._defaults = defaults or {}
        self._buildable = buildable
        self._readable = readable

        self._items = self._build_items(plan.refs)
        self._by_path = {item.info.path: item for item in self._items}
        self._by_name = {item.info.name: item for item in self._items}

    @staticmethod
    def _build_items(refs: list[PyVariableRefPlan]) -> list[_VariableItem]:
        """把编译计划中的变量引用转换为内部条目列表。

        重名变量用其所属路径限定名称，并去掉开头的 `Root.`。

        Args:
            refs: 按存储顺序排列的变量引用。

        Returns:
            与 `refs` 等长的内部条目列表，顺序不变。
        """
        raw_names = [ref.name for ref in refs]
        duplicate_names = {name for name in raw_names if raw_names.count(name) > 1}

        items: list[_VariableItem] = []
        for ref in refs:
            name = ref.name
            if name in duplicate_names:
                # 限定名即路径去掉前导 "Root." 后的结果，
                # 不存在该前缀时保持原样
                owner, name = (
                    ref.path.rsplit("::", 1) if "::" in ref.path else ("", ref.path)
                )
                parts = owner.split(".") if owner else []
                if parts and parts[0] == "Root":
                    parts = parts[1:]
                name = f"{'.'.join(parts)}.{name}" if parts else name
            info = VariableInfo(
                name=name,
                path=ref.path,
                kind=ref.kind,
                dim=tuple(ref.dim),
                unit=ref.unit,
                description=ref.description,
                default_value=ref.default_value,
                manifold=cast(ManifoldType | None, ref.manifold),
                representation=cast(SO3Representation | None, ref.representation),
            )
            items.append(_VariableItem(info=info, start=ref.start, size=ref.size))
        return items

    @property
    def keys(self) -> list[str]:
        """按存储顺序返回全部变量的完整路径。

        Returns:
            完整路径列表，顺序与扁平向量一致。
        """
        return [item.info.path for item in self._items]

    @property
    def names(self) -> list[str]:
        """按存储顺序返回全部变量的短名称。

        Returns:
            短名称列表，重名时已被所属路径限定。
        """
        return [item.info.name for item in self._items]

    @property
    def infos(self) -> list[VariableInfo]:
        """按存储顺序返回全部变量的元数据。

        Returns:
            `VariableInfo` 列表，顺序与扁平向量一致。
        """
        return [item.info for item in self._items]

    def layout_rows(self) -> list[dict[str, Any]]:
        """返回带扁平切片信息的布局行，供文档表格使用。

        Returns:
            每行一个字典，包含名称、路径、维度、单位、描述、默认值、流形、
            表示方式以及 `start`、`stop`、`size` 三个切片字段。
        """
        return [
            {
                "name": item.info.name,
                "path": item.info.path,
                "kind": item.info.kind,
                "dim": item.info.dim,
                "unit": item.info.unit,
                "description": item.info.description,
                "default_value": item.info.default_value,
                "manifold": item.info.manifold,
                "representation": item.info.representation,
                "start": item.start,
                "stop": item.start + item.size,
                "size": item.size,
            }
            for item in self._items
        ]

    def info(self, key_or_name: str) -> VariableInfo:
        """按完整路径或短名称查询单个变量的元数据。

        Args:
            key_or_name: 变量的完整路径或短名称。

        Returns:
            该变量的 `VariableInfo`。

        Raises:
            KeyError: 当路径与短名称都匹配不到变量时抛出。
        """
        return self._resolve_one(key_or_name).info

    def resolve(self, key_or_name: str) -> list[str]:
        """把完整路径或短名称解析为规范完整路径。

        Args:
            key_or_name: 变量的完整路径或短名称。

        Returns:
            只含该变量完整路径的单元素列表。

        Raises:
            KeyError: 当路径与短名称都匹配不到变量时抛出。
        """
        return [self._resolve_one(key_or_name).info.path]

    def __getitem__(self, key_or_name: str) -> VariableInfo:
        """按路径或短名称取变量元数据，等价于 `info`。"""
        return self.info(key_or_name)

    def build(
        self,
        values: Mapping[str | VariableInfo, BuildValue[ArrayT]] | None = None,
    ) -> ArrayT:
        """按计划顺序打包全部变量，缺失切片用默认值或零填充。

        Args:
            values: 变量路径、短名称或 `VariableInfo` 到值的映射；缺省为 `None`，
                表示全部使用默认值或零。

        Returns:
            按计划顺序排列的扁平后端向量。

        Raises:
            TypeError: 当该空间不允许 `build` 时抛出。
            ValueError: 当某个值无法转换为该变量的声明形状时抛出。
        """
        if not self._buildable:
            raise TypeError(f"{self.kind} variables cannot be built into a vector.")

        values_by_path = self._normalize_values(values or {})
        if self.total_size == 0:
            return self._backend.zeros((0,))

        parts: list[ArrayT] = []
        for item in self._items:
            path = item.info.path
            if path in values_by_path:
                value = values_by_path[path]
            elif path in self._defaults:
                value = self._defaults[path]
            else:
                parts.append(self._backend.zeros((item.size,)))
                continue

            try:
                backend_value = self._backend.array(value, item.info.dim)
            except ValueError as error:
                raise ValueError(
                    f"invalid value for {self.kind} variable {path!r}: {error}"
                ) from error
            parts.append(self._backend.flatten(backend_value))

        if not parts:
            return self._backend.zeros((self.total_size,))
        return self._backend.concatenate(parts, axis=0)

    @overload
    def read(
        self,
        flat: NDArray[NumpyDTypeT],
        *,
        by: Literal["name", "path"] = "name",
    ) -> dict[str, NDArray[NumpyDTypeT]]: ...

    @overload
    def read(
        self,
        flat: ArrayT,
        *,
        by: Literal["name", "path"] = "name",
    ) -> dict[str, ArrayT]: ...

    def read(
        self,
        flat: ArrayT | NDArray[Any],
        *,
        by: Literal["name", "path"] = "name",
    ) -> dict[str, ArrayT] | dict[str, NDArray[Any]]:
        """把扁平向量切分为变量字典，并恢复声明的维度。

        Args:
            flat: 按计划顺序排列的扁平向量。
            by: 返回字典的键类型，`"name"` 用短名称，`"path"` 用完整路径，
                默认为 `"name"`。

        Returns:
            短名称或完整路径到切片值的字典，多维变量已重塑回声明维度。

        Raises:
            TypeError: 当该空间不允许 `read` 时抛出。
            ValueError: 当 `by` 不是 `"name"` 或 `"path"`，或扁平向量长度不符时抛出。
        """
        if not self._readable:
            raise TypeError(f"{self.kind} variables cannot be read from a vector.")
        if by not in {"name", "path"}:
            raise ValueError("VariableView.read(by=...) must be 'name' or 'path'.")

        if isinstance(flat, np.ndarray):
            if flat.size != self.total_size:
                raise ValueError(
                    f"expected flat {self.kind} vector with {self.total_size} values, "
                    f"got {flat.size}"
                )
            host_result: dict[str, NDArray[Any]] = {}
            for item in self._items:
                host_sliced = flat[item.start : item.start + item.size]
                if len(item.info.dim) > 1:
                    host_sliced = host_sliced.reshape(item.info.dim)
                key = item.info.name if by == "name" else item.info.path
                host_result[key] = host_sliced
            return host_result

        if self._backend.size(flat) != self.total_size:
            raise ValueError(
                f"expected flat {self.kind} vector with {self.total_size} values, "
                f"got {self._backend.size(flat)}"
            )
        result: dict[str, ArrayT] = {}
        for item in self._items:
            backend_sliced = self._backend.slice(
                flat, item.start, item.start + item.size
            )

            if len(item.info.dim) > 1:
                backend_sliced = self._backend.reshape(backend_sliced, item.info.dim)

            key = item.info.name if by == "name" else item.info.path
            result[key] = backend_sliced
        return result

    def default(self) -> ArrayT:
        """返回参数空间默认值的扁平向量。

        Returns:
            按计划顺序排列的默认参数向量。

        Raises:
            TypeError: 当该空间不是参数空间 `p` 时抛出。
        """
        if self.kind != "p":
            raise TypeError("Only parameter variables provide default().")
        return self.build()

    def slice_for(self, key_or_name: str) -> slice:
        """返回指定变量在扁平向量中的切片。

        Args:
            key_or_name: 变量的完整路径或短名称。

        Returns:
            覆盖该变量元素的 `slice` 对象。

        Raises:
            KeyError: 当路径与短名称都匹配不到变量时抛出。
        """
        item = self._resolve_one(key_or_name)
        return slice(item.start, item.start + item.size)

    def _normalize_values(
        self, values: Mapping[str | VariableInfo, BuildValue[ArrayT]]
    ) -> dict[str, BuildValue[ArrayT]]:
        """把混合键的取值映射规范化为按完整路径索引的字典。

        Args:
            values: 键可以是完整路径、短名称或 `VariableInfo` 的取值映射。

        Returns:
            完整路径到取值的字典。

        Raises:
            KeyError: 当映射中出现未知路径或未知短名称时抛出。
        """
        path_values: dict[str, BuildValue[ArrayT]] = {}
        for key, value in values.items():
            if isinstance(key, VariableInfo):
                self._ensure_known_path(key.path)
                path_values[key.path] = value
                continue
            item = self._resolve_one(key)
            path_values[item.info.path] = value
        return path_values

    def _resolve_one(self, key_or_name: str) -> _VariableItem:
        """按完整路径或短名称解析出内部条目。

        Args:
            key_or_name: 变量的完整路径或短名称。

        Returns:
            对应的内部条目。

        Raises:
            KeyError: 当路径与短名称都匹配不到变量时抛出。
        """
        if key_or_name in self._by_path:
            return self._by_path[key_or_name]
        if key_or_name in self._by_name:
            return self._by_name[key_or_name]
        raise KeyError(f"Unknown {self.kind} variable '{key_or_name}'.")

    def _ensure_known_path(self, path: str) -> None:
        """校验完整路径存在，不存在时抛出异常。

        Args:
            path: 待校验的变量完整路径。

        Raises:
            KeyError: 当路径不在该空间中时抛出。
        """
        if path not in self._by_path:
            raise KeyError(f"Unknown {self.kind} variable path '{path}'.")


__all__ = [
    "VariableInfo",
    "VariableView",
]
