"""
fr.resource 资源命名空间
=======================

通过 ``fr.resource`` 访问的外部资源声明。

当前支持
--------
- ``interpolator(name, grid_points, values, ...)`` — 查找表/插值器
"""

from __future__ import annotations

from typing import Any

from ..._core import PyResource, _fr_resource, _get_current_builder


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
        res = _fr_resource(
            path,
            name,
            "interpolator",
            {
                "grid_points": grid_points,
                "values": values,
                "method": method,
                "n_out": n_out,
            },
        )
        return res


# 单例实例，作为 ``fr.resource`` 被导出
resource = ResourceNamespace()
