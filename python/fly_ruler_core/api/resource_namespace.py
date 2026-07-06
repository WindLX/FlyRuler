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
        """声明一个查找表/插值器资源。"""
        builder = _get_current_builder()
        path = f"{builder.scope_path}::{name}"

        if method not in {"linear", "cubic"}:
            raise ValueError(f"Unsupported interpolator method: {method!r}")

        grid_arrays = [np.asarray(g, dtype=float).reshape(-1) for g in grid_points]
        if len(grid_arrays) != 1:
            raise ValueError("Only 1-D interpolator resources are currently supported")
        if grid_arrays[0].ndim != 1 or grid_arrays[0].size == 0:
            raise ValueError("Interpolator grid must be a non-empty 1-D array")

        values_arr = np.asarray(values, dtype=float)
        if values_arr.ndim == 0:
            raise ValueError("Interpolator values must be at least 1-D")
        if values_arr.shape[0] != grid_arrays[0].size:
            raise ValueError(
                "Interpolator values first dimension must match grid length"
            )

        output_shape = tuple(values_arr.shape[1:])
        inferred_n_out = int(np.prod(output_shape)) if output_shape else 1
        if n_out is not None and n_out != inferred_n_out:
            raise ValueError(
                f"n_out={n_out} does not match values output size {inferred_n_out}"
            )

        data = {
            "grid_points": [arr.tolist() for arr in grid_arrays],
            "values": values_arr.tolist(),
            "method": method,
            "n_out": inferred_n_out,
            "output_shape": list(output_shape),
        }

        return _fr_resource(
            path,
            name,
            "interpolator",
            data=data,
            input_dims=[list(arr.shape) for arr in grid_arrays],
            output_dim=[inferred_n_out],
            value_shape=list(values_arr.shape),
            grid_shape=list(grid_arrays[0].shape),
            method=method,
            n_out=inferred_n_out,
            output_shape=list(output_shape) if output_shape else [1],
        )


# 单例实例，作为 ``fr.resource`` 被导出
resource = ResourceNamespace()
