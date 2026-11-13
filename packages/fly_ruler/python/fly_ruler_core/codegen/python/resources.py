"""为生成的 Python 模块准备资源（插值表）模板上下文。"""

from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import product
from typing import Literal

from fly_ruler_core.codegen.python.casadi_lowering import CasADiExpressionLowerer
from fly_ruler_core.codegen.python.numpy_lowering import NumPyLikeExpressionLowerer
from fly_ruler_core.codegen.python.templates import render
from fly_ruler_core.codegen.resources import (
    CubicResource,
    MatrixResource,
    ResourceCatalog,
)
from fly_ruler_core.model.assets import _PAYLOADS

_SANITIZE_RE = re.compile(r"[^a-zA-Z0-9_]")


def sanitize_identifier(name: str) -> str:
    """把名称中不能出现在标识符里的字符替换成 `_`。

    Args:
        name: 原始名称，通常是资源的模型路径。

    Returns:
        只含字母、数字与下划线的名称，可直接写进生成的源码。
    """
    return _SANITIZE_RE.sub("_", name)


@dataclass(frozen=True)
class ResourceCode:
    """资源初始化源码及它声明的共享样条函数名；不修改调用者状态。"""

    source: str
    cubic_axes: dict[str, tuple[str, tuple[str, ...]]]


def render_resources(
    catalog: ResourceCatalog,
    *,
    backend_name: str,
    lowering: CasADiExpressionLowerer | NumPyLikeExpressionLowerer,
    cubic_implementation: Literal["symbolic", "fused"],
) -> ResourceCode:
    """生成资源初始化、共享轴函数与后端构造器，不在通用生成器解释资源字段。"""
    share_cubic_axes = backend_name != "casadi" or cubic_implementation == "symbolic"
    cubic_axes: dict[str, dict[str, object]] = {}
    axis_bindings: dict[str, tuple[str, tuple[str, ...]]] = {}
    resources: list[dict[str, object]] = []
    matrices: list[dict[str, object]] = []
    for spec in catalog.specs:
        path = spec.path
        channel_order = None
        if isinstance(spec, MatrixResource):
            if spec.sparsity is not None:
                matrices.append(
                    {
                        "path": path,
                        "shape": spec.shape,
                        "row_ptr": lowering.resource_array(spec.sparsity.row_ptr),
                        "columns": lowering.resource_array(spec.sparsity.columns),
                    }
                )
                if backend_name == "casadi":
                    channel_order = f"_MATRICES[{path!r}].channel_order"
            if spec.table is None:
                value = lowering.resource_array(spec.values)
                if channel_order is not None:
                    value = f"np.asarray({value}).reshape(-1)[{channel_order}]"
                resources.append(
                    {
                        "path": path,
                        "safe_name": sanitize_identifier(path),
                        "method": "constant",
                        "values_expr": value,
                    }
                )
                continue
            spec = spec.table
        shared = (
            backend_name == "casadi"
            and cubic_implementation == "symbolic"
            and isinstance(spec, CubicResource)
        )
        grid_shape = (
            spec.shared_coefficient_grid.shape[:-1]
            if isinstance(spec, CubicResource) and shared
            else spec.coefficient_grid.shape[:-1]
            if isinstance(spec, CubicResource)
            else spec.grid_shape
        )
        ndim = len(grid_shape)
        n_out = spec.n_out
        if n_out == 0:
            resources.append(
                {
                    "path": path,
                    "safe_name": sanitize_identifier(path),
                    "method": "constant",
                    "values_expr": lowering.zeros("(0,)"),
                }
            )
            continue
        method = "cubic" if isinstance(spec, CubicResource) else "linear"
        safe_name = sanitize_identifier(path)
        function_base = re.sub(r"_+", "_", f"fr_{safe_name}")
        if isinstance(spec, CubicResource):
            breaks = spec.knots if shared else spec.breaks
            basis = spec.basis
            break_exprs = [lowering.resource_array(g) for g in breaks]
            if shared:
                mode = int(spec.extrapolation == "linear")
                break_exprs = [f"ca.vertcat({mode}, {value})" for value in break_exprs]
            basis_exprs = [lowering.resource_array(g) for g in basis]
            if share_cubic_axes:
                if isinstance(lowering, CasADiExpressionLowerer):
                    axis_bindings[path] = (safe_name, spec.axis_groups)
                for group, nodes, polynomials in zip(
                    spec.axis_groups, break_exprs, basis_exprs, strict=True
                ):
                    cubic_axes[group] = {
                        "group": group,
                        "breaks": nodes,
                        "basis": polynomials,
                    }
            coefficient_source = (
                spec.shared_coefficients if shared else spec.coefficients
            )
            coefficient_grid = (
                spec.shared_coefficient_grid if shared else spec.coefficient_grid
            )
            coefficients_expr = lowering.resource_array(
                coefficient_source,
                reshape=repr((*grid_shape, n_out)),
                inline_value=None
                if _PAYLOADS.is_ref(coefficient_source)
                else coefficient_grid.tolist(),
            )
            if channel_order is not None:
                coefficients_expr = (
                    f"np.asarray({coefficients_expr}).reshape({(*grid_shape, n_out)!r})"
                    f"[..., {channel_order}]"
                )
            resources.append(
                {
                    "path": path,
                    "safe_name": safe_name,
                    "method": method,
                    "function_name": function_base,
                    "ndim": ndim,
                    "n_out": n_out,
                    "grid_sizes": list(grid_shape),
                    "dimensions": list(range(ndim)),
                    "reverse_dimensions": list(reversed(range(ndim))),
                    "breaks": break_exprs,
                    "span_counts": list(spec.span_counts),
                    "basis": basis_exprs,
                    "axis_groups": list(spec.axis_groups),
                    "coefficients": coefficients_expr,
                    "support_offsets": list(product(range(4), repeat=ndim)),
                    "patch_shape": repr((*(4 for _ in grid_shape), n_out)),
                }
            )
            continue
        grid_exprs = [lowering.resource_array(g, reshape="-1") for g in spec.grids]
        values_expr = lowering.resource_array(
            spec.values,
            reshape=repr((*grid_shape, -1)),
            inline_value=None
            if _PAYLOADS.is_ref(spec.values)
            else spec.values_grid.tolist(),
        )

        if channel_order is not None:
            # 在生成模块初始化时对所有节点统一预排，查询函数直接产出 CSC 系数。
            # 不回写原 payload，也不在每次 table(q) 后重新排列动态长向量。
            values_expr = (
                f"np.asarray({values_expr}).reshape({(*grid_shape, n_out)!r})"
                f"[..., {channel_order}]"
            )

        if backend_name == "casadi":
            # 一次重排原节点表；源码不为每个输出复制一段 payload 读取。
            value_columns = (
                f"np.asarray({values_expr}).reshape({(*grid_shape, n_out)!r})"
                f".reshape((-1, {n_out}), order='F').T"
            )
            resources.append(
                {
                    "path": path,
                    "safe_name": safe_name,
                    "grids": grid_exprs,
                    "ndim": ndim,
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
                    "grid_sizes": list(grid_shape),
                    "values_expr": values_expr,
                    "method": method,
                    "n_out": n_out,
                    "ndim": ndim,
                    "dimensions": list(range(ndim)),
                    # 角点选择子是静态模型元数据。输出一张紧凑矩阵后，
                    # NumPy/JAX 可用单次操作收集全部角点，
                    # 而不必把 2**ndim 个标量项展开进生成的
                    # 源码与 JAX 轨迹。
                    "corner_bits": [
                        [
                            (corner_index >> (ndim - axis - 1)) & 1
                            for axis in range(ndim)
                        ]
                        for corner_index in range(1 << ndim)
                    ],
                }
            )
    source = render(
        "resource_init.jinja2",
        backend_type=backend_name,
        backend_module="casadi" if backend_name == "casadi" else "numpy",
        local_alias=lowering.alias,
        resources=resources,
        matrices=matrices,
        cubic_resource_module={
            "symbolic": "fly_ruler_core.codegen.casadi.resources",
            "fused": "fly_ruler_core.codegen.casadi.cubic_kernel",
        }[cubic_implementation],
        share_cubic_axes=share_cubic_axes,
        cubic_axes=list(cubic_axes.values()),
    )
    return ResourceCode(source, axis_bindings)
