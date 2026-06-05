"""
fr.resource 资源命名空间
=======================

通过 ``fr.resource`` 访问的外部资源声明。

资源数据留在 Python 侧，Rust IR 只接收元数据（path, name, kind）。
运行时通过 ``EvalContext.resource_data`` 注入。

当前支持
--------
- ``interpolator(name, grid_points, values, ...)`` — 查找表/插值器
"""

from __future__ import annotations

from typing import Any

from ..._core import PyResource, _fr_resource, _get_current_builder

# ---------------------------------------------------------------------------
# Module-level registry: path -> raw data dict
# Rust 侧不持有资源数据，只保留元数据；运行时从这里读取。
# ---------------------------------------------------------------------------
_RESOURCE_REGISTRY: dict[str, dict[str, Any]] = {}


def _get_resource_data(path: str) -> dict[str, Any] | None:
    """Retrieve raw resource data for a given path."""
    return _RESOURCE_REGISTRY.get(path)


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
        """声明一个查找表/插值器资源。

        数据存储在 Python 侧 ``_RESOURCE_REGISTRY`` 中；
        仅元数据（path, name, kind）传入 Rust IR。
        """
        builder = _get_current_builder()
        path = f"{builder.scope_path}::{name}"

        _RESOURCE_REGISTRY[path] = {
            "grid_points": grid_points,
            "values": values,
            "method": method,
            "n_out": n_out,
        }

        res = _fr_resource(path, name, "interpolator")
        return res


# 单例实例，作为 ``fr.resource`` 被导出
resource = ResourceNamespace()
