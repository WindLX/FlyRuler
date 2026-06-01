"""
fr.resource 资源命名空间
=======================

通过 ``fr.resource`` 访问的外部资源声明。

资源声明在追踪期间被记录到 ``SystemIR.resources`` 和/或
``BlockIR.resources`` 中，并在运行时通过 ``ResourceIR.__call__``
生成求值表达式。

当前支持
--------
- ``interpolator(name, grid_points, values, ...)`` — 查找表/插值器
"""

from __future__ import annotations

from typing import Any

from ..ir.expr import ResourceIR
from ..trace.tracer import current_scope


class ResourceNamespace:
    """
    资源声明命名空间，通过 ``fr.resource`` 访问。

    在 ``@fr.block`` 或 ``@fr.system`` 函数体内使用。
    """

    def interpolator(
        self,
        name: str,
        grid_points: Any,
        values: Any,
        *,
        method: str = "linear",
        n_out: int | None = None,
    ) -> ResourceIR:
        """
        声明一个查找表/插值器资源。

        在运行时，可通过 ``resource(coords...)`` 在给定坐标处
        查询插值器。

        Parameters
        ----------
        name : str
            资源名称。
        grid_points : Any
            网格点坐标（列表或数组）。
        values : Any
            网格点上的值。
        method : str
            插值方法（``"linear"``, ``"nearest"`` 等）。
        n_out : int | None
            输出维度（如不指定则自动推断）。

        Returns
        -------
        ResourceIR
            声明的资源对象，可在运行时调用。
        """
        scope = current_scope()
        path = f"{scope.path}::{name}"
        res = ResourceIR(
            path=path,
            name=name,
            kind="interpolator",
            data={
                "grid_points": grid_points,
                "values": values,
                "method": method,
                "n_out": n_out,
            },
        )

        # 若在组件作用域内声明，同时也注册到组件
        if scope.kind == "block":
            assert scope.block is not None
            scope.block.resources[name] = res

        scope.system.resources[path] = res
        return res


# 单例实例，作为 ``fr.resource`` 被导出
resource = ResourceNamespace()
