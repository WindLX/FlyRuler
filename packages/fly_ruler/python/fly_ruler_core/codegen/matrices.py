"""一次准备矩阵资源形状与局部 DAG 视图，供能力检查和 lowering 共用。"""

from collections.abc import Mapping
from dataclasses import dataclass

from fly_ruler_core._core import PyExprNode
from fly_ruler_core.codegen.expressions import PlanExpressions
from fly_ruler_core.codegen.resources import MatrixResource, ResourceCatalog


@dataclass(frozen=True)
class MatrixView:
    path: str
    shape: tuple[int, int]
    transposed: bool = False


def matrix_view(
    node: PyExprNode,
    shapes: Mapping[str, tuple[int, int]],
    cache: dict[str, MatrixView | None] | None = None,
) -> MatrixView | None:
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
                    view = MatrixView(path, shapes[path])
            chain.append((key, False))
            break
    for key, transposed in reversed(chain):
        if view is not None and transposed:
            view = MatrixView(view.path, view.shape[::-1], not view.transposed)
        if key is not None:
            views[key] = view
    return view


@dataclass(frozen=True)
class MatrixProduct:
    """局部矩阵表向量消费者；资源调用保留查询依赖，不穿越物理端口。"""

    view: MatrixView
    call: PyExprNode
    right: PyExprNode


def matrix_product(
    node: PyExprNode, shapes: Mapping[str, tuple[int, int]]
) -> MatrixProduct | None:
    if node.op != "matmul" or not node.args:
        return None
    left, right = node.args
    if len(right.shape or right.dim or ()) != 1:
        return None
    view = matrix_view(left, shapes)
    if view is None or view.transposed:
        return None
    current = left
    while current.kind == "signal" and not current.path and current.expr is not None:
        current = current.expr
    if current.op != "resource_call":
        return None
    return MatrixProduct(view, current, right)


class MatrixAnalysis:
    """从已解码资源和活 DAG 构造只属于本次编译的矩阵索引。"""

    def __init__(
        self, resources: ResourceCatalog, expressions: PlanExpressions
    ) -> None:
        matrices = [r for r in resources.specs if isinstance(r, MatrixResource)]
        self.shapes = {r.path: r.shape for r in matrices}
        self.sparse_shapes = {
            r.path: r.shape for r in matrices if r.sparsity is not None
        }
        self.products = {
            node.expr_id: product
            for node, _ in expressions.operations
            if node.expr_id is not None
            and (product := matrix_product(node, self.shapes)) is not None
        }
        self.views: dict[str, MatrixView | None] = {}
        for node, _ in expressions.operations:
            matrix_view(node, self.sparse_shapes, self.views)
