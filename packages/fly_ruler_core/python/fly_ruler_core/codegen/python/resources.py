"""Resource template preparation for generated Python modules."""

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
    """Replace non-identifier characters with ``_`` for generated code."""
    return _SANITIZE_RE.sub("_", name)


def resource_map_from_plan(plan: PyCompiledPlan) -> ResourceMap:
    """Read normalized resource payloads from a Rust ``PyCompiledPlan``."""
    return dict(plan.resources)


def resource_template_context(
    resource_map: Mapping[str, Mapping[str, object]] | None,
    *,
    backend_name: str,
    lowering: CasADiExpressionLowerer | NumPyLikeExpressionLowerer,
) -> list[dict[str, object]]:
    """Convert resource specs into ``resource_init.jinja2`` context items."""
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
            # CasADi's interpolant expects one Fortran-ordered scalar table per
            # output channel. An external payload keeps the slice expression in
            # generated source; a small inline table can be flattened now.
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
                    # Corner selectors are static model metadata. Emitting one
                    # compact matrix lets NumPy/JAX gather every corner in a
                    # single operation instead of expanding 2**ndim scalar
                    # terms into the generated source and JAX trace.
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
