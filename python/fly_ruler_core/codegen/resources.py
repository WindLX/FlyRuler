"""Resource template preparation for generated Python modules."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any, cast

import numpy as np

from ..artifacts import ResourceMap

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
        grid_arrs = [np.asarray(g, dtype=float).reshape(-1) for g in grid_raw]
        if len(grid_arrs) != 1:
            raise ValueError(f"Resource {path!r}: only 1-D interpolators are supported")
        values_arr = np.asarray(values_raw, dtype=float)
        if values_arr.shape[0] != grid_arrs[0].size:
            raise ValueError(
                f"Resource {path!r}: values length does not match grid length"
            )
        values_2d = values_arr.reshape((grid_arrs[0].size, -1))
        n_out = int(values_2d.shape[1])
        safe_name = sanitize_identifier(path)
        function_base = re.sub(r"_+", "_", f"fr_{safe_name}")

        if backend_name == "casadi":
            value_columns = [
                {
                    "function_name": f"{function_base}_{i}",
                    "values": repr(values_2d[:, i].tolist()),
                }
                for i in range(n_out)
            ]
            resources.append(
                {
                    "path": path,
                    "safe_name": safe_name,
                    "grid": repr(grid_arrs[0].tolist()),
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
                    "grid": repr(grid_arrs[0].tolist()) if grid_arrs else "[]",
                    "values": repr(values_2d.tolist()),
                    "method": method,
                    "n_out": n_out,
                    "columns": list(range(n_out)),
                }
            )
    return resources
