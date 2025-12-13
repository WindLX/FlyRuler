from __future__ import annotations

from typing import Type, Generator, Any
from dataclasses import dataclass

from rich.table import Table

from ..core import MathBackend, Mou
from ..core.exceptions import DefinitionError, ShapeMismatchError
from ..utils import get_console


@dataclass
class LayoutEntry:
    """记录单个变量在扁平向量中的位置信息"""

    path: str  # 完整路径 e.g., "aircraft.aero.alpha"
    global_slice: slice  # 在扁平向量中的切片
    shape: tuple[int, ...]  # 原始形状
    size: int  # 展平后的元素数量
    offset: int  # 起始索引
    default: Any = None  # 可选的默认值


class VectorLayout:
    """
    管理层次化变量到扁平向量的映射。

    主要功能：
    1. 编译期：构建变量名到索引的映射 (Registry)。
    2. 运行期：提供 flatten (结构化->扁平) 和 unflatten (扁平->结构化) 的辅助方法。
    """

    def __init__(self):
        self._entries: dict[str, LayoutEntry] = {}
        self._total_size: int = 0
        self._insertion_order: list[str] = []

    @property
    def total_size(self) -> int:
        return self._total_size

    def add(self, path: str, shape: tuple[int, ...], default: Any = None) -> None:
        """
        向布局中添加一个变量。

        Args:
            path: 变量的全限定名 (e.g. "sys.sub.x")
            shape: 变量的形状 (e.g. (3, 3))
            default: 可选的默认值 (仅 Param 使用)
        """
        if path in self._entries:
            raise DefinitionError(
                f"Variable '{path}' already exists in layout.", "VectorLayout"
            )

        # 计算展平后的大小
        # 注意：CasADi 和 NumPy/JAX 默认的 reshape 行为可能不同，
        # 但这里我们只关心元素总数。具体的 reshape 顺序由 backend 处理。
        size = 1
        for dim in shape:
            size *= dim

        start = self._total_size
        end = start + size

        entry = LayoutEntry(
            path=path,
            global_slice=slice(start, end),
            shape=shape,
            size=size,
            offset=start,
            default=default,
        )

        self._entries[path] = entry
        self._insertion_order.append(path)
        self._total_size += size

    def get_entry(self, path: str) -> LayoutEntry:
        """获取变量的布局信息"""
        if path not in self._entries:
            raise KeyError(f"Variable '{path}' not found in layout.")
        return self._entries[path]

    def get_slice(self, path: str) -> slice:
        """直接获取变量的切片"""
        return self.get_entry(path).global_slice

    def contains(self, path: str) -> bool:
        return path in self._entries

    def items(self) -> Generator[tuple[str, LayoutEntry], None, None]:
        """遍历所有条目"""
        for path in self._insertion_order:
            yield path, self._entries[path]

    # --- 运行时辅助方法 ---

    def flatten_structure(
        self, backend: Type[MathBackend[Mou]], data: dict[str, Mou]
    ) -> Mou:
        """
        将结构化字典转换为扁平向量。

        Args:
            data: 包含所有变量的字典 {path: value}
            backend: 用于执行 concatenation 的后端
        """
        vector_parts = []

        # 按照布局定义的顺序遍历，确保顺序一致
        for path in self._insertion_order:
            if path not in data:
                if self._entries[path].default is not None:
                    data[path] = self._entries[path].default
                else:
                    # 这是一个严格检查，实际使用中可能希望允许部分缺失并填0？
                    # 目前设计为严格模式，方便调试
                    raise DefinitionError(
                        f"Missing variable '{path}' in data dictionary required for flattening.",
                        "VectorLayout",
                    )

            val = data[path]
            entry = self._entries[path]

            flat_shape = (entry.size,)

            try:
                flat_val = backend.reshape(val, flat_shape)
            except Exception as e:
                raise ShapeMismatchError(
                    src_shape=val.shape,
                    tgt_shape=flat_shape,
                    context=f"Flattening variable '{path}'",
                ) from e

            vector_parts.append(flat_val)

        if not vector_parts:
            return backend.zeros((0,))

        return backend.vector(vector_parts)

    def unflatten_structure(
        self, backend: Type[MathBackend[Mou]], flat_vector: Mou
    ) -> dict[str, Mou]:
        """
        将扁平向量还原为结构化字典。
        """
        result = {}

        for path, entry in self.items():
            # 1. 切片提取 (Backend 需支持 slice 操作)
            slice_val = flat_vector[entry.global_slice]

            # 2. 恢复形状 (统一使用 backend.reshape)
            try:
                if entry.shape == (1,) or entry.shape == ():
                    # 标量/0D 情况：有些后端 reshape 可能会产生维度歧义，
                    # 显式 reshape 到 (1,) 或 (1, 1) 比较安全，或者直接使用 slice 结果
                    result[path] = slice_val
                else:
                    result[path] = backend.reshape(slice_val, entry.shape)
            except Exception as e:
                raise ShapeMismatchError(
                    src_shape=(entry.size,),
                    tgt_shape=entry.shape,
                    context=f"Unflattening variable '{path}'",
                ) from e

        return result

    def debug_print(self):
        console = get_console()
        table = Table(title=f"Layout (Total Size: {self.total_size})")

        table.add_column("Path", style="cyan", no_wrap=True)
        table.add_column("Shape", style="magenta")
        table.add_column("Size", justify="right", style="green")
        table.add_column("Slice", style="yellow")

        for path, entry in self.items():
            table.add_row(
                path,
                str(entry.shape),
                str(entry.size),
                f"[{entry.global_slice.start}:{entry.global_slice.stop}]",
            )

        console.print(table)
