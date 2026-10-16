"""`fr.resource` 资源命名空间。

通过 `fr.resource` 声明外部资源。资源数据直接写入 Rust-owned SystemIR，
CodeGen 从编译后的 plan 读取资源 payload 并固化进生成模块。

支持 `interpolator(...)` 查找表与 `sparse_pattern(...)` 静态 CSR 结构。
"""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
from numpy.typing import ArrayLike

from .._core import PyResource, _fr_resource, _get_current_builder
from ..codegen.resources import prepare_interpolator
from ..payloads import PAYLOADS
from .sparse import SparsePattern


class _ResourceNamespace:
    """资源声明命名空间，通过 `fr.resource` 访问。

    插值表与静态稀疏索引使用同一 SystemIR 资源和 payload 生命周期。
    """

    def sparse_pattern(
        self,
        name: str,
        *,
        shape: tuple[int, int],
        row_ptr: ArrayLike,
        columns: ArrayLike,
    ) -> SparsePattern:
        """声明规范 CSR 稀疏结构，不把系数加入静态配置。

        Args:
            name: 当前模型作用域内唯一的资源名。
            shape: 正整数矩阵维度 ``(rows, columns)``。
            row_ptr: 长度 rows+1 的非递减行起点，首项 0、末项 nnz。
            columns: 各行严格递增且不重复的零基列索引，长度 nnz。

        Returns:
            供 ``fr.math.sparse_matvec`` 使用的有类型模式句柄。

        Raises:
            ValueError: CSR 形状、整数索引、范围或行内排序不合法。

        Note:
            不按数值阈值删除任何元素；动态系数等于零仍保留其导数。
            大索引数组使用原有 payload/assets 持久化，不写入标量属性。
        """
        if len(shape) != 2 or any(type(n) is not int or n <= 0 for n in shape):
            raise ValueError("sparse shape requires two positive integers")
        pointers = np.asarray(row_ptr)
        cols = np.asarray(columns)
        if (
            pointers.ndim != 1
            or pointers.dtype.kind not in "iu"
            or pointers.size != shape[0] + 1
        ):
            raise ValueError("CSR row_ptr requires rows+1 integers")
        if cols.ndim != 1 or (cols.size and cols.dtype.kind not in "iu"):
            raise ValueError("CSR columns requires a 1-D integer array")
        pointers = pointers.astype(np.int64)
        cols = cols.astype(np.int64)
        if (
            pointers[0] != 0
            or pointers[-1] != cols.size
            or np.any(np.diff(pointers) < 0)
        ):
            raise ValueError("CSR row_ptr must run monotonically from 0 to nnz")
        if np.any(cols < 0) or np.any(cols >= shape[1]):
            raise ValueError("CSR column index out of range")
        for start, stop in zip(pointers[:-1], pointers[1:], strict=True):
            if np.any(np.diff(cols[start:stop]) <= 0):
                raise ValueError(
                    "CSR columns must be strictly increasing within each row"
                )
        builder = _get_current_builder()
        path = f"{builder.scope_path}::{name}"
        resource = _fr_resource(
            path,
            name,
            "sparse_pattern",
            output_dim=[shape[0]],
            data={
                "kind": "sparse_pattern",
                "shape": list(shape),
                "row_ptr": PAYLOADS.externalize(
                    pointers, kind="resource", path=path, role="row_ptr"
                ),
                "columns": PAYLOADS.externalize(
                    cols, kind="resource", path=path, role="columns"
                ),
            },
        )
        return SparsePattern(resource, shape, int(cols.size))

    def interpolator(
        self,
        name: str,
        grid_points: Sequence[ArrayLike],
        values: ArrayLike,
        *,
        method: str = "linear",
        n_out: int | None = None,
    ) -> PyResource:
        """声明一个查找表/插值器资源。

        Args:
            name: 资源名称，必须在当前 SystemIR 范围内唯一。
            grid_points: 每轴的一维数据节点；linear 至少两点，
                cubic 至少四个有限且严格递增的点。
            values: 网格点对应的输出值数组，前导维度须与网格长度一致。
            method: 插值方法，支持 `"linear"` 或 `"cubic"`，默认 `"linear"`。
            n_out: 输出维度；省略时从 `values` 推断，默认 `None`。

        Returns:
            PyResource: 表示已声明插值器资源的对象。

        Note:
            多维 ``linear`` 使用多线性插值。内部节点选择右侧胞，表外沿端胞
            外推。CasADi、JAX 与 PyTorch 保留胞内的混合导数；同一轴的二阶
            导数在胞内为零，跨轴混合导数可以非零。节点处的 AD 对应所选胞，
            不表示跨节点光滑。Native 生成代码沿用 CasADi 的表值与导数图，
            NumPy 只提供数值求值。

            ``cubic`` 是固定表的多维张量积 not-a-knot 三次样条，域内 C²。
            声明时按轴准备紧凑系数，各后端对同一表达式求导；查询坐标不裁切，
            表外延续首末多项式片。三阶导数不保证跨 knot 连续。
            ``values.shape = (*grid_shape, *output_shape)``，尾部输出轴按原顺序
            展平为 ``n_out`` 个通道。求导对象仅为查询坐标。

        Raises:
            ValueError: 方法不受支持、网格或取值形状不合法时抛出。
        """
        builder = _get_current_builder()
        path = f"{builder.scope_path}::{name}"

        prepared = prepare_interpolator(path, grid_points, values, method, n_out)

        return _fr_resource(
            path,
            name,
            "interpolator",
            data=prepared.payload,
            input_dims=prepared.input_dims,
            output_dim=[prepared.n_out],
            value_shape=prepared.value_shape,
            grid_shape=prepared.grid_shape,
            method=prepared.method,
            n_out=prepared.n_out,
            output_shape=prepared.output_shape,
        )


# 单例实例，作为 `fr.resource` 被导出
resource = _ResourceNamespace()
"""`fr.resource` 暴露的资源声明命名空间单例。"""
