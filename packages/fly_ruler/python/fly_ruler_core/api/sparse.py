"""静态 CSR 结构的声明句柄；动态系数仍是普通 Signal 输入。"""

from dataclasses import dataclass

from .._core import PyResource


@dataclass(frozen=True)
class SparsePattern:
    """由 ``fr.resource.sparse_pattern`` 声明的静态稀疏模式。

    不包含矩阵系数。系数按规范 CSR 行序传入 ``fr.math.sparse_matvec``，
    包括显式存储的零；未存储位置才是结构零。
    """

    resource: PyResource
    """持久化到 SystemIR 的资源引用。"""
    shape: tuple[int, int]
    """矩阵的行数与列数。"""
    nnz: int
    """显式存储的元素数，不随运行值改变。"""


__all__ = ["SparsePattern"]
