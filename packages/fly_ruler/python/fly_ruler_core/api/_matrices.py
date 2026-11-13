"""矩阵声明：统一输入分类、静态布局准备与资源登记。"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

from fly_ruler_core._core import (
    PyIrBuilder,
    PyResource,
    PySignal,
    _fr_resource,
    _get_current_builder,
    expr,
)
from fly_ruler_core.model.resources._declarations import _InterpolatorDeclaration

from ._assets import _externalize
from ._interpolation import _prepare_interpolator
from .types import ArrayValue


@dataclass(frozen=True)
class _PreparedMatrix:
    """静态矩阵的逻辑形状、系数与可选索引；尚未绑定模型作用域。"""

    shape: tuple[int, int]
    coefficients: NDArray[np.float64]
    sparsity: tuple[NDArray[np.int64], NDArray[np.int64]] | None

    @classmethod
    def prepare(
        cls, values: ArrayLike, grid_axes: int, sparse: bool
    ) -> _PreparedMatrix:
        """校验 (*grid_shape, rows, columns) 实数矩阵，并持有系数快照。

        grid_axes 指前导插值轴数；sparse 按所有节点的严格非零并集提取结构，
        不根据阈值删项。返回对象不绑定 builder，非法类型或形状立即报错。
        """
        matrix_values = np.asarray(values)
        if matrix_values.dtype.kind not in "fiu":
            raise TypeError("Matrix resources require finite real numerical data")
        if matrix_values.ndim != grid_axes + 2 or any(
            n < 1 for n in matrix_values.shape[-2:]
        ):
            raise ValueError(
                "Matrix values require shape (*grid_shape, rows, columns) "
                "with positive rows/columns"
            )
        matrix_values = np.asarray(matrix_values, dtype=np.float64)
        if not np.all(np.isfinite(matrix_values)):
            raise ValueError("Matrix data must be finite")
        shape = (matrix_values.shape[-2], matrix_values.shape[-1])
        if not sparse:
            # 与字面量声明一样持有定值快照，不让载荷引用借用调用者的可变数组。
            coefficients = matrix_values.reshape((*matrix_values.shape[:-2], -1)).copy()
            return cls(shape, coefficients, None)
        nonzero = matrix_values != 0
        if grid_axes:
            nonzero = np.any(nonzero, axis=tuple(range(grid_axes)))
        rows, columns = np.nonzero(nonzero)
        row_ptr = np.r_[0, np.cumsum(np.bincount(rows, minlength=shape[0]))]
        return cls(shape, matrix_values[..., rows, columns], (row_ptr, columns))

    def register(
        self,
        builder: PyIrBuilder,
        name: str | None,
        table: _InterpolatorDeclaration | None = None,
    ) -> PyResource:
        """把已准备的数据登记进当前 Rust IR；仅此处处理载荷与命名。"""
        if name is None:
            paths = set(builder.resource_paths)
            index = len(paths)
            name = f"_matrix_{index}"
            while f"{builder.scope_path}::{name}" in paths:
                index += 1
                name = f"_matrix_{index}"
        path = f"{builder.scope_path}::{name}"
        data: dict[str, object] = {
            "kind": "matrix",
            "shape": list(self.shape),
            "sparse": self.sparsity is not None,
        }
        if self.sparsity is not None:
            row_ptr, columns = self.sparsity
            data["row_ptr"] = _externalize(
                row_ptr, kind="resource", path=path, role="row_ptr"
            )
            data["columns"] = _externalize(
                columns, kind="resource", path=path, role="columns"
            )
        if table is None:
            data["values"] = _externalize(
                self.coefficients, kind="resource", path=path, role="values"
            )
        else:
            data.update(table.payload)
        return _fr_resource(
            path,
            name,
            "matrix",
            data=data,
            input_dims=[[1] for _ in table.input_dims] if table is not None else [],
            output_dim=list(self.shape),
        )


def _declare_matrix(data: ArrayValue, *, sparse: bool) -> PySignal:
    """保留符号/Bool/作用域外表达式；作用域内实数常量共用资源路径。"""
    if type(sparse) is not bool:
        raise TypeError("sparse must be a bool")
    values = np.asarray(data)
    if values.dtype.kind == "O" and any(
        isinstance(value, PySignal) for value in values.flat
    ):
        return expr("matrix", data)
    if values.dtype.kind == "b" and not sparse:
        return expr("matrix", data)
    builder = _get_current_builder(required=False)
    if builder is None:
        if sparse:
            raise ValueError(
                "Sparse matrix resources require an active model build scope"
            )
        return expr("matrix", data)
    matrix = _PreparedMatrix.prepare(values, 0, sparse)
    resource = matrix.register(builder, None)
    return resource()


def _declare_matrix_table(
    name: str,
    grids: Sequence[ArrayLike],
    values: ArrayLike,
    *,
    method: str,
    sparse: bool,
) -> PyResource:
    """固定节点矩阵先准备公共结构，再复用插值校验与载荷生命周期。"""
    if type(sparse) is not bool:
        raise TypeError("sparse must be a bool")
    if len(grids) == 0:
        raise ValueError("matrix_table requires at least one grid axis")
    builder = _get_current_builder()
    matrix = _PreparedMatrix.prepare(values, len(grids), sparse)
    table = _prepare_interpolator(
        f"{builder.scope_path}::{name}", grids, matrix.coefficients, method, None
    )
    return matrix.register(builder, name, table)
