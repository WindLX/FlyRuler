"""一次准备矩阵资源形状与局部 DAG 视图，供能力检查和 lowering 共用。"""

from collections.abc import Mapping
from dataclasses import dataclass

from fly_ruler_core._core import PyExprNode

from .expressions import _PlanExpressions
from .resources import _MatrixResource, _ResourceCatalog


@dataclass(frozen=True)
class _MatrixView:
    """静态矩阵资源路径、逻辑 shape 与转置标记，不持有数值工作区。"""

    path: str
    shape: tuple[int, int]
    transposed: bool = False


def _matrix_view(
    node: PyExprNode,
    shapes: Mapping[str, tuple[int, int]],
    cache: dict[str, _MatrixView | None] | None = None,
) -> _MatrixView | None:
    """迭代追踪局部资源/转置链；cache由一次分析持有，不跨编译保存。"""
    if not shapes:
        return None
    views = {} if cache is None else cache
    chain: list[tuple[str | None, bool]] = []
    current = node
    view = None
    while True:
        # 物理端口是数组ABI边界，不能复用其编写期表达式的稀疏视图。
        if current.kind == "signal" and current.path:
            break
        key = current.expr_id
        if key is not None and key in views:
            view = views[key]
            break
        if current.kind == "signal" and current.expr is not None:
            chain.append((key, False))
            current = current.expr
        elif current.kind == "expr" and current.op == "transpose":
            chain.append((key, True))
            current = (current.args or [])[0]
        else:
            if current.kind == "expr" and current.op == "resource_call":
                resource = (current.kwargs or {}).get("resource")
                path = resource.path if resource is not None else None
                if path is not None and path in shapes:
                    view = _MatrixView(path, shapes[path])
            chain.append((key, False))
            break
    for key, transposed in reversed(chain):
        if view is not None and transposed:
            view = _MatrixView(view.path, view.shape[::-1], not view.transposed)
        if key is not None:
            views[key] = view
    return view


@dataclass(frozen=True)
class _MatrixProduct:
    """局部矩阵表向量消费者；资源调用保留查询依赖，不穿越物理端口。"""

    view: _MatrixView
    call: PyExprNode
    right: PyExprNode


def _matrix_product(
    node: PyExprNode, shapes: Mapping[str, tuple[int, int]]
) -> _MatrixProduct | None:
    """识别受支持的静态资源矩阵乘积；不满足条件时返回 None 让通用 lowering 处理。"""
    if node.op != "matmul" or not node.args:
        return None
    left, right = node.args
    if len(right.shape or right.dim or ()) != 1:
        return None
    view = _matrix_view(left, shapes)
    if view is None or view.transposed:
        return None
    current = left
    while current.kind == "signal" and not current.path and current.expr is not None:
        current = current.expr
    if current.op != "resource_call":
        return None
    return _MatrixProduct(view, current, right)


class _MatrixAnalysis:
    """从已解码资源和活 DAG 构造只属于本次编译的矩阵索引。"""

    def __init__(
        self, resources: _ResourceCatalog, expressions: _PlanExpressions
    ) -> None:
        """从资源和共同表达式视图固定矩阵形状、视图与可融合乘积，不读取运行时参数。"""
        matrices = [r for r in resources.specs if isinstance(r, _MatrixResource)]
        self.shapes = {r.path: r.shape for r in matrices}
        self.sparse_shapes = {
            r.path: r.shape for r in matrices if r.sparsity is not None
        }
        self.products = {
            node.expr_id: product
            for node, _ in expressions.operations
            if node.expr_id is not None
            and (product := _matrix_product(node, self.shapes)) is not None
        }
        self.views: dict[str, _MatrixView | None] = {}
        for node, _ in expressions.operations:
            _matrix_view(node, self.sparse_shapes, self.views)
