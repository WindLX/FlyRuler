"""`fr.resource` 资源命名空间。

通过 `fr.resource` 声明外部资源。资源数据直接写入 Rust-owned SystemIR，
CodeGen 从编译后的 plan 读取资源 payload 并固化进生成模块。

当前支持 `interpolator(name, grid_points, values, ...)` 查找表/插值器。
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .._core import PyResource, _fr_resource, _get_current_builder
from ..payloads import PAYLOADS


class _ResourceNamespace:
    """资源声明命名空间，通过 `fr.resource` 访问。

    当前提供 `interpolator` 声明查找表/插值器，资源直接写入当前 SystemIR。
    """

    def interpolator(
        self,
        name: str,
        grid_points: Any,
        values: Any,
        *,
        method: str = "linear",
        n_out: int | None = None,
    ) -> PyResource:
        """声明一个查找表/插值器资源。

        Args:
            name: 资源名称，必须在当前 SystemIR 范围内唯一。
            grid_points: 每个维度的网格点列表，每项是至少含两个点的 1-D 数组。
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

        Raises:
            ValueError: 方法不受支持、网格或取值形状不合法时抛出。
        """
        builder = _get_current_builder()
        path = f"{builder.scope_path}::{name}"

        if method not in {"linear", "cubic"}:
            raise ValueError(f"Unsupported interpolator method: {method!r}")

        grid_arrays = [np.asarray(g, dtype=float).reshape(-1) for g in grid_points]
        if not grid_arrays:
            raise ValueError("Interpolator requires at least one grid dimension")
        if any(grid.ndim != 1 or grid.size < 2 for grid in grid_arrays):
            raise ValueError(
                "Each interpolator grid must be a 1-D array with at least two points"
            )
        if len(grid_arrays) > 1 and method != "linear":
            raise ValueError("Multi-dimensional interpolators support method='linear'")

        values_arr = np.asarray(values, dtype=float)
        grid_shape = tuple(grid.size for grid in grid_arrays)
        if values_arr.ndim < len(grid_arrays):
            raise ValueError(
                "Interpolator values must include one leading axis per grid"
            )
        if values_arr.shape[: len(grid_arrays)] != grid_shape:
            raise ValueError(
                "Interpolator values leading dimensions must match grid lengths"
            )

        output_shape = tuple(values_arr.shape[len(grid_arrays) :])
        inferred_n_out = int(np.prod(output_shape)) if output_shape else 1
        if n_out is not None and n_out != inferred_n_out:
            raise ValueError(
                f"n_out={n_out} does not match values output size {inferred_n_out}"
            )

        data = {
            "grid_points": [
                PAYLOADS.externalize(
                    arr,
                    kind="resource",
                    path=path,
                    role=f"grid_points_{index}",
                )
                for index, arr in enumerate(grid_arrays)
            ],
            "values": PAYLOADS.externalize(
                values_arr,
                kind="resource",
                path=path,
                role="values",
            ),
            "method": method,
            "n_out": inferred_n_out,
            "output_shape": list(output_shape),
        }
        value_shape_meta = (
            list(values_arr.shape) if values_arr.ndim <= 2 else [int(values_arr.size)]
        )
        grid_shape_meta = (
            list(grid_shape) if len(grid_shape) <= 2 else [int(np.prod(grid_shape))]
        )

        return _fr_resource(
            path,
            name,
            "interpolator",
            data=data,
            input_dims=[list(arr.shape) for arr in grid_arrays],
            output_dim=[inferred_n_out],
            value_shape=value_shape_meta,
            grid_shape=grid_shape_meta,
            method=method,
            n_out=inferred_n_out,
            output_shape=list(output_shape) if output_shape else [1],
        )


# 单例实例，作为 `fr.resource` 被导出
resource = _ResourceNamespace()
"""`fr.resource` 暴露的资源声明命名空间单例。"""
