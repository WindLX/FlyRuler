"""
fr.resource 资源命名空间
=======================

通过 ``fr.resource`` 访问的外部资源声明。

资源数据直接写入 Rust-owned SystemIR。CodeGen 从编译后的 plan 读取资源
payload 并把资源固化进生成模块。

当前支持
--------
- ``interpolator(name, grid_points, values, ...)`` — 查找表/插值器
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .._core import PyResource, _fr_resource, _get_current_builder
from ..payloads import PAYLOADS


class ResourceNamespace:
    """资源声明命名空间，通过 ``fr.resource`` 访问。"""

    def interpolator(
        self,
        name: str,
        grid_points: Any,
        values: Any,
        *,
        method: str = "linear",
        n_out: int | None = None,
    ) -> PyResource:
        """
        声明一个查找表/插值器资源。

        Args:
            name: 资源名称，必须在当前 SystemIR 范围内唯一。
            grid_points: 每个维度的网格点列表，必须是 1-D 数组，至少包含两个点。
                多维插值器仅支持线性方法。
            values: 网格点对应的输出值数组，必须与 ``grid_points`` 的形状匹配。
            method: 插值方法，支持 ``linear`` 或 ``cubic``。
            n_out: 输出维度，默认为根据 ``values`` 推断。

        Returns:
            一个 ``PyResource`` 对象，表示声明的插值器资源。
        Raises:
            ValueError: 如果输入参数不符合要求。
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


# 单例实例，作为 ``fr.resource`` 被导出
resource = ResourceNamespace()
