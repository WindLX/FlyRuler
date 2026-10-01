"""为生成的 Python 模块准备资源（插值表）模板上下文。"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import cast

import numpy as np

from ..._core import PyCompiledPlan
from ...artifacts import ResourceMap
from ...payloads import PAYLOADS
from .casadi_lowering import CasADiExpressionLowerer
from .numpy_lowering import NumPyLikeExpressionLowerer

_SANITIZE_RE = re.compile(r"[^a-zA-Z0-9_]")


def sanitize_identifier(name: str) -> str:
    """把名称中不能出现在标识符里的字符替换成 `_`。

    Args:
        name: 原始名称，通常是资源的模型路径。

    Returns:
        只含字母、数字与下划线的名称，可直接写进生成的源码。
    """
    return _SANITIZE_RE.sub("_", name)


def resource_map_from_plan(plan: PyCompiledPlan) -> ResourceMap:
    """从 Rust 的 `PyCompiledPlan` 读出规范化后的资源 payload 映射。

    Args:
        plan: 已编译的模型计划。

    Returns:
        资源路径到 payload 字典的映射，供生成代码按引用加载。
    """
    return dict(plan.resources)


def resource_template_context(
    resource_map: Mapping[str, Mapping[str, object]] | None,
    *,
    backend_name: str,
    lowering: CasADiExpressionLowerer | NumPyLikeExpressionLowerer,
) -> list[dict[str, object]]:
    """把资源规格转换成 `resource_init.jinja2` 可用的上下文项。

    逐项校验插值网格与值的形状，再交给 lowering 生成网格与取值表达式。CasADi
    分支按输出通道拆成 Fortran 序标量表，其余后端输出紧凑的角点选择器。

    Args:
        resource_map: 资源路径到 payload 的映射；为 `None` 时不生成任何项。
        backend_name: 目标后端名，`"casadi"` 走插值函数分支。
        lowering: 表达式降级器，决定网格与取值在源码里的写法。

    Returns:
        每个资源一项的模板上下文列表。

    Raises:
        ValueError: 资源缺少插值网格、多维插值使用非 linear 方法，
            或 values 的前导形状与网格不匹配。
    """
    resources: list[dict[str, object]] = []
    for path, data in (resource_map or {}).items():
        grid_raw = cast(Sequence[object], data.get("grid_points", []))
        values_raw: object = data.get("values", [])
        method = str(data.get("method", "linear"))
        grid_arrs = [
            np.asarray(PAYLOADS.resolve(g), dtype=float).reshape(-1) for g in grid_raw
        ]
        if not grid_arrs:
            raise ValueError(f"Resource {path!r}: missing interpolation grid")
        if len(grid_arrs) > 1 and method != "linear":
            raise ValueError(
                f"Resource {path!r}: ND interpolation only supports linear method"
            )
        values_arr = np.asarray(PAYLOADS.resolve(values_raw), dtype=float)
        grid_shape = tuple(grid.size for grid in grid_arrs)
        if values_arr.shape[: len(grid_arrs)] != grid_shape:
            raise ValueError(
                f"Resource {path!r}: values leading shape does not match grid"
            )
        values_grid = values_arr.reshape((*grid_shape, -1))
        n_out = int(values_grid.shape[-1])
        safe_name = sanitize_identifier(path)
        function_base = re.sub(r"_+", "_", f"fr_{safe_name}")
        grid_exprs = [lowering.resource_array(g, reshape="-1") for g in grid_raw]
        values_expr = lowering.resource_array(
            values_raw,
            reshape=repr((*grid_shape, -1)),
            inline_value=values_grid.tolist(),
        )

        if backend_name == "casadi":
            # CasADi 的插值器要求每个输出通道一张 Fortran 顺序的标量表。
            # 走外部 payload 时，生成的源码保留切片表达式；
            # 较小的内联表可以现在就展平。
            value_columns: list[dict[str, str]] = []
            for index in range(n_out):
                if PAYLOADS.is_ref(values_raw):
                    key = cast(dict[str, object], values_raw)["asset_key"]
                    column_values = (
                        f"_load_payload_array({key!r})"
                        f".reshape({repr((*grid_shape, -1))})"
                        f"[..., {index}].flatten(order='F').tolist()"
                    )
                else:
                    column_values = repr(
                        values_grid[..., index].flatten(order="F").tolist()
                    )
                value_columns.append(
                    {
                        "function_name": f"{function_base}_{index}",
                        "values": column_values,
                    }
                )
            resources.append(
                {
                    "path": path,
                    "safe_name": safe_name,
                    "grids": grid_exprs,
                    "ndim": len(grid_arrs),
                    "method": method,
                    "n_out": n_out,
                    "solver": "linear" if method == "linear" else "bspline",
                    "function_name": function_base,
                    "symbol_name": f"x_{function_base}",
                    "value_columns": value_columns,
                }
            )
        else:
            resources.append(
                {
                    "path": path,
                    "safe_name": safe_name,
                    "grids": grid_exprs,
                    "grid_sizes": [int(grid.size) for grid in grid_arrs],
                    "values_expr": values_expr,
                    "method": method,
                    "n_out": n_out,
                    "ndim": len(grid_arrs),
                    "dimensions": list(range(len(grid_arrs))),
                    # 角点选择子是静态模型元数据。输出一张紧凑矩阵后，
                    # NumPy/JAX 可用单次操作收集全部角点，
                    # 而不必把 2**ndim 个标量项展开进生成的
                    # 源码与 JAX 轨迹。
                    "corner_bits": [
                        [
                            (corner_index >> (len(grid_arrs) - axis - 1)) & 1
                            for axis in range(len(grid_arrs))
                        ]
                        for corner_index in range(1 << len(grid_arrs))
                    ],
                }
            )
    return resources


__all__: list[str] = []
