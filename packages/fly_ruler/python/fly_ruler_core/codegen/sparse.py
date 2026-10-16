"""矩阵资源的紧凑后端内核；静态索引只在模块初始化时准备。"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np
from numpy.typing import ArrayLike, NDArray

from ..runtime.backend import JaxArray, TorchArray


@dataclass(frozen=True)
class SparseMatrixKernel:
    """模块初始化绑定的静态结构；每次仅消费动态系数与右端项。"""

    multiply: Callable[..., object]
    dense: Callable[..., object]


@dataclass(frozen=True)
class CscMatrixLayout:
    """原生CasADi矩阵构造及其静态通道排列，不包装后端已有矩阵代数。"""

    construct: Callable[..., object]
    channel_order: NDArray[np.int64]


def build_sparse_matrix(
    backend: str,
    shape: Sequence[int],
    row_ptr: ArrayLike,
    columns: ArrayLike,
    *,
    device: str | None = None,
) -> SparseMatrixKernel | CscMatrixLayout:
    """支持二维矩阵、转置与多右端项，不向模型端口暴露稀疏对象。"""
    n_rows, n_cols = shape
    pointers = np.asarray(row_ptr, dtype=np.int64)
    cols = np.asarray(columns, dtype=np.int64)
    rows = np.repeat(np.arange(n_rows), np.diff(pointers))
    if backend == "casadi":
        import casadi as ca

        # channel_order 只供初始化时预排静态节点/系数；construct 不重排运行值。
        # 原始资源保留逐行顺序，其他消费者及其他后端不受 CSC 视图影响。
        order = np.lexsort((rows, cols))
        col_ptr = np.r_[0, np.cumsum(np.bincount(cols, minlength=n_cols))]
        sparsity = ca.Sparsity(n_rows, n_cols, col_ptr.tolist(), rows[order].tolist())
        values = ca.MX.sym("matrix_values", cols.size)
        construct = ca.Function(
            "sparse_matrix",
            [values],
            [ca.MX(sparsity, values)],
            {"always_inline": True},
        )

        return CscMatrixLayout(construct, order)
    if backend == "numpy":

        def numpy_multiply(
            values: NDArray[np.float64],
            x: NDArray[np.float64],
            transposed: bool = False,
        ) -> NDArray[np.float64]:
            dst, src = (cols, rows) if transposed else (rows, cols)
            m, n = (n_cols, n_rows) if transposed else (n_rows, n_cols)
            right = np.asarray(x)
            if right.ndim < 2:
                return np.bincount(
                    dst,
                    weights=values.reshape(-1) * right.reshape(-1)[src],
                    minlength=m,
                ).astype(np.float64, copy=False)
            # NumPy无AD；逐右端使用bincount，避免重复索引的二维add.at开销。
            right = right.reshape(n, -1)
            result = np.empty((m, right.shape[1]), dtype=values.dtype)
            for column in range(right.shape[1]):
                result[:, column] = np.bincount(
                    dst, weights=values.reshape(-1) * right[:, column][src], minlength=m
                )
            return result

        def numpy_dense(
            values: NDArray[np.float64], transposed: bool = False
        ) -> NDArray[np.float64]:
            result = np.zeros((n_rows, n_cols), dtype=values.dtype)
            result[rows, cols] = values.reshape(-1)
            return result.T if transposed else result

        return SparseMatrixKernel(numpy_multiply, numpy_dense)
    if backend == "jax":
        import jax.numpy as jnp

        jrows, jcols = jnp.asarray(rows), jnp.asarray(cols)

        def jax_multiply(
            values: JaxArray, x: JaxArray, transposed: bool = False
        ) -> JaxArray:
            dst, src = (jcols, jrows) if transposed else (jrows, jcols)
            m, n = (n_cols, n_rows) if transposed else (n_rows, n_cols)
            right = jnp.asarray(x)
            if right.ndim < 2:
                products = values.reshape(-1) * right.reshape(-1)[src]
                return jnp.zeros(m, dtype=products.dtype).at[dst].add(products)
            products = values.reshape(-1, 1) * right.reshape(n, -1)[src]
            result = (
                jnp.zeros((m, products.shape[1]), dtype=products.dtype)
                .at[dst]
                .add(products)
            )
            return result

        def jax_dense(values: JaxArray, transposed: bool = False) -> JaxArray:
            result = (
                jnp.zeros((n_rows, n_cols), dtype=values.dtype)
                .at[jrows, jcols]
                .set(values.reshape(-1))
            )
            return result.T if transposed else result

        return SparseMatrixKernel(jax_multiply, jax_dense)
    if backend == "torch":
        import torch

        trows = torch.as_tensor(rows, dtype=torch.long, device=device)
        tcols = torch.as_tensor(cols, dtype=torch.long, device=device)

        def torch_multiply(
            values: TorchArray, x: TorchArray, transposed: bool = False
        ) -> TorchArray:
            dst, src = (tcols, trows) if transposed else (trows, tcols)
            m, n = (n_cols, n_rows) if transposed else (n_rows, n_cols)
            if x.ndim < 2:
                products = values.reshape(-1) * x.reshape(-1)[src]
                return torch.zeros(
                    m, dtype=products.dtype, device=products.device
                ).scatter_add(0, dst, products)
            products = values.reshape(-1, 1) * x.reshape(n, -1)[src]
            result = torch.zeros(
                (m, products.shape[1]), dtype=products.dtype, device=products.device
            )
            result = result.scatter_add(0, dst[:, None].expand_as(products), products)
            return result

        def torch_dense(values: TorchArray, transposed: bool = False) -> TorchArray:
            result = torch.zeros(
                n_rows * n_cols, dtype=values.dtype, device=values.device
            )
            result = result.scatter(
                0, trows * n_cols + tcols, values.reshape(-1)
            ).reshape(n_rows, n_cols)
            return result.T if transposed else result

        return SparseMatrixKernel(torch_multiply, torch_dense)
    raise ValueError(f"Unsupported sparse matrix backend: {backend!r}")
