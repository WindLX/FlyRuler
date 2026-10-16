"""静态 CSR 模式的后端内核；索引转换只在模块初始化时执行。"""

from collections.abc import Callable, Sequence
from typing import cast

import numpy as np
from numpy.typing import ArrayLike, NDArray

from ..runtime.backend import JaxArray, TorchArray


def build_sparse_matvec(
    backend: str,
    shape: Sequence[int],
    row_ptr: ArrayLike,
    columns: ArrayLike,
    *,
    device: str | None = None,
) -> Callable[..., object]:
    """将持久化 CSR 索引绑定为后端可微乘积，不捕获运行期系数。"""
    n_rows, n_cols = shape
    pointers = np.asarray(row_ptr, dtype=np.int64)
    cols = np.asarray(columns, dtype=np.int64)
    rows = np.repeat(np.arange(n_rows), np.diff(pointers))
    if backend == "casadi":
        import casadi as ca

        # CSR -> CSC 的置换与结构只构建一次；values 始终是动态输入。
        order = np.lexsort((rows, cols))
        col_ptr = np.r_[0, np.cumsum(np.bincount(cols, minlength=n_cols))]
        sparsity = ca.Sparsity(n_rows, n_cols, col_ptr.tolist(), rows[order].tolist())
        values = ca.MX.sym("values", cols.size)
        x = ca.MX.sym("x", n_cols)
        matrix = ca.MX(sparsity, values[order.tolist()])
        return cast(
            Callable[..., object],
            ca.Function(
                "sparse_matvec",
                [values, x],
                [ca.mtimes(matrix, x)],
                {"never_inline": True},
            ),
        )
    if backend == "numpy":

        def numpy_matvec(
            values: NDArray[np.float64], x: NDArray[np.float64]
        ) -> NDArray[np.float64]:
            return np.bincount(
                rows, weights=values.reshape(-1) * x.reshape(-1)[cols], minlength=n_rows
            ).astype(np.float64, copy=False)

        return numpy_matvec
    if backend == "jax":
        import jax.numpy as jnp

        jax_rows, jax_cols = jnp.asarray(rows), jnp.asarray(cols)

        def jax_matvec(values: JaxArray, x: JaxArray) -> JaxArray:
            products = values.reshape(-1) * x.reshape(-1)[jax_cols]
            return jnp.zeros(n_rows, dtype=products.dtype).at[jax_rows].add(products)

        return jax_matvec
    if backend == "torch":
        import torch

        torch_rows = torch.as_tensor(rows, dtype=torch.long, device=device)
        torch_cols = torch.as_tensor(cols, dtype=torch.long, device=device)

        def torch_matvec(values: TorchArray, x: TorchArray) -> TorchArray:
            products = values.reshape(-1) * x.reshape(-1)[torch_cols]
            result = torch.zeros(n_rows, dtype=products.dtype, device=products.device)
            return result.scatter_add(0, torch_rows, products)

        return torch_matvec
    raise ValueError(f"Unsupported sparse matvec backend: {backend!r}")


__all__: list[str] = []
