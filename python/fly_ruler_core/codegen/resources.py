"""Resource template preparation for generated Python modules."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from itertools import product
from typing import Any, cast

import numpy as np

from ..artifacts import ResourceMap
from ..payloads import is_payload_ref, resolve_payload_refs

_SANITIZE_RE = re.compile(r"[^a-zA-Z0-9_]")


def sanitize_identifier(name: str) -> str:
    """Replace non-identifier characters with ``_`` for generated code."""
    return _SANITIZE_RE.sub("_", name)


def resource_map_from_plan(plan: object) -> ResourceMap:
    """Read normalized resource payloads from a Rust ``PyCompiledPlan``."""
    resources = getattr(plan, "resources", None)
    return dict(resources or {})


def resource_template_context(
    resource_map: Mapping[str, Mapping[str, object]] | None,
    *,
    backend_name: str,
) -> list[dict[str, object]]:
    """Convert resource specs into ``resource_init.jinja2`` context items."""
    resources: list[dict[str, object]] = []
    for path, data in (resource_map or {}).items():
        grid_raw = cast(Sequence[object], data.get("grid_points", []))
        values_raw: Any = data.get("values", [])
        method = str(data.get("method", "linear"))
        grid_arrs = [
            np.asarray(resolve_payload_refs(g), dtype=float).reshape(-1)
            for g in grid_raw
        ]
        if not grid_arrs:
            raise ValueError(f"Resource {path!r}: missing interpolation grid")
        if len(grid_arrs) > 1 and method != "linear":
            raise ValueError(
                f"Resource {path!r}: ND interpolation only supports linear method"
            )
        values_arr = np.asarray(resolve_payload_refs(values_raw), dtype=float)
        grid_shape = tuple(grid.size for grid in grid_arrs)
        if values_arr.shape[: len(grid_arrs)] != grid_shape:
            raise ValueError(
                f"Resource {path!r}: values leading shape does not match grid"
            )
        values_grid = values_arr.reshape((*grid_shape, -1))
        n_out = int(values_grid.shape[-1])
        safe_name = sanitize_identifier(path)
        function_base = re.sub(r"_+", "_", f"fr_{safe_name}")
        grid_exprs = [
            _payload_array_expr(g, backend_name=backend_name, reshape="-1")
            for g in grid_raw
        ]
        values_expr = _payload_array_expr(
            values_raw,
            backend_name=backend_name,
            reshape=repr((*grid_shape, -1)),
            inline_value=values_grid.tolist(),
        )

        if backend_name == "casadi":
            value_columns = [
                {
                    "function_name": f"{function_base}_{i}",
                    "values": _casadi_column_values_expr(
                        values_raw,
                        values_grid,
                        grid_shape=grid_shape,
                        index=i,
                    ),
                }
                for i in range(n_out)
            ]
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
                    "corners": [
                        {"bits": list(bits)}
                        for bits in product((0, 1), repeat=len(grid_arrs))
                    ],
                }
            )
    return resources


def _payload_array_expr(
    value: object,
    *,
    backend_name: str,
    reshape: str | None = None,
    inline_value: object | None = None,
) -> str:
    if is_payload_ref(value):
        key = cast(dict[str, object], value)["asset_key"]
        expr = f"_load_payload_array({key!r})"
        if backend_name == "casadi":
            expr = f"{expr}.reshape({reshape})" if reshape else expr
        else:
            alias = "jnp" if backend_name == "jax" else "np"
            expr = f"{alias}.asarray({expr})"
            if reshape:
                expr = f"{expr}.reshape({reshape})"
        return expr
    if backend_name == "casadi":
        resolved = resolve_payload_refs(value)
        return repr(np.asarray(resolved, dtype=float).reshape(-1).tolist())
    alias = "jnp" if backend_name == "jax" else "np"
    literal = (
        inline_value
        if inline_value is not None
        else np.asarray(resolve_payload_refs(value), dtype=float).tolist()
    )
    return f"{alias}.array({repr(literal)})"


def _casadi_column_values_expr(
    value: object,
    values_grid: np.ndarray,
    *,
    grid_shape: tuple[int, ...],
    index: int,
) -> str:
    if is_payload_ref(value):
        key = cast(dict[str, object], value)["asset_key"]
        return (
            f"_load_payload_array({key!r}).reshape({repr((*grid_shape, -1))})"
            f"[..., {index}].flatten(order='F').tolist()"
        )
    return repr(values_grid[..., index].flatten(order="F").tolist())
