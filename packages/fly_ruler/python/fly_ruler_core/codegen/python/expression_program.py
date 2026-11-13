"""把共享 IR 表达式整理成确定性的 block 局部 SSA 程序。

FlyRuler 的建模 API 与持久化 IR 保留共享 DAG，`expr_id` 标识声明会话中的表达式。
后端通过只读节点视图访问表达式，不展开持久化文档。

本模块把同一个 Block 执行阶段的全部根节点转成紧凑的 SSA 程序，`expr_id` 只
用来避免重复访问同一棵副本子树。公共子表达式消重改用语义 SHA-256 指纹，因此
两次独立建模会话产生相同的程序，也与刻意忽略会话内表达式 ID 的 artifact key
保持兼容。
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from types import MappingProxyType

from fly_ruler_core._core import PyExprNode


@dataclass(frozen=True)
class _ExpressionBinding:
    """降级前的一条拓扑有序 SSA 赋值。"""

    name: str
    """SSA 变量名，由序号与安全化的算子名拼成。"""
    operation: str
    """产生该赋值的表达式算子名。"""
    shape: tuple[int, ...]
    """该赋值结果的形状。"""
    node: PyExprNode
    """产生该赋值的原始 IR 表达式节点。"""


@dataclass(frozen=True)
class _ExpressionResult:
    """一个 Block 结果根节点，以及它共享的临时变量（若有）。"""

    target: str
    """结果在 Block 中的目标路径。"""
    node: PyExprNode
    """结果对应的 IR 表达式节点。"""
    reference: str | None
    """该结果复用到的 SSA 变量名；没有共享节点时为 `None`。"""


@dataclass(frozen=True)
class _ExpressionProgram:
    """同一 Block 阶段内全部结果共享的确定性 SSA 图。"""

    bindings: tuple[_ExpressionBinding, ...]
    """按拓扑序排列的 SSA 赋值。"""
    results: tuple[_ExpressionResult, ...]
    """该阶段每个结果根节点的落点。"""
    references: Mapping[str, str]
    """`expr_id` 到可复用 SSA 变量名的只读映射。"""


@dataclass(frozen=True)
class _LoweredAssignment:
    """一条 SSA 赋值在后端源码中的写法。"""

    name: str
    """SSA 变量名。"""
    operation: str
    """产生该赋值的表达式算子名。"""
    shape: tuple[int, ...]
    """该赋值结果的形状。"""
    code: str
    """计算该赋值的后端源码表达式。"""


@dataclass(frozen=True)
class _LoweredResult:
    """填充一个 Block 结果项所需的后端源码。"""

    target: str
    """结果在 Block 中的目标路径。"""
    code: str
    """写回该结果的后端源码表达式。"""


@dataclass(frozen=True)
class _LoweredExpressionProgram:
    """具体 lowering 返回、可直接交给模板的表达式程序。"""

    assignments: tuple[_LoweredAssignment, ...]
    """按拓扑序排列的后端赋值。"""
    results: tuple[_LoweredResult, ...]
    """每个结果项对应的后端源码。"""


@dataclass(frozen=True)
class _BlockPhase:
    """一个执行阶段的原始根、共享表达式和降低结果。"""

    roots: tuple[tuple[str, PyExprNode], ...]
    expression: _ExpressionProgram
    program: _LoweredExpressionProgram


@dataclass(frozen=True)
class _BlockVariant:
    """同一 Block 在一个执行切片中的两阶段计算。"""

    suffix: str
    phase1: _BlockPhase
    phase2: _BlockPhase


def _build_expression_program(
    roots: Sequence[tuple[str, PyExprNode]],
) -> _ExpressionProgram:
    """对同一 Block 阶段的表达式根节点做去重与拓扑排序。

    嵌套访问器把规范化集中在一处：物理信号由完整路径与元数据共同标识；路径为
    空、且带内层表达式的信号是透明的，直接继承内层表达式的指纹；关键字参数按键名
    排序，位置参数保持原顺序，与算子语义一致。

    Args:
        roots: 该阶段每个结果的目标名与 IR 表达式根节点，按调用顺序给出。

    Returns:
        赋值按拓扑序排列、结果按输入顺序排列的 SSA 程序。

    Raises:
        ValueError: 表达式节点缺少算子名，或节点类型未知。
    """

    bindings: list[_ExpressionBinding] = []
    binding_by_fingerprint: dict[str, _ExpressionBinding] = {}
    fingerprint_by_expr_id: dict[str, str] = {}
    references: dict[str, str] = {}

    def visit(node: PyExprNode) -> str:
        """对子表达式后序访问并计算语义身份，复用等价绑定而不跨作用域合并变量。"""
        expr_id = node.expr_id
        if expr_id is not None and expr_id in fingerprint_by_expr_id:
            fingerprint = fingerprint_by_expr_id[expr_id]
            binding = binding_by_fingerprint.get(fingerprint)
            if binding is not None:
                references[expr_id] = binding.name
            return fingerprint

        if node.kind == "signal":
            # 物理信号即使在声明中保留了编写期表达式，也仍是叶子节点。
            # 代码生成期间只有空路径的表达式包装信号
            # 应当被透明展开。
            if not (node.path or "") and node.expr is not None:
                fingerprint = visit(node.expr)
                binding = binding_by_fingerprint.get(fingerprint)
                if expr_id is not None:
                    fingerprint_by_expr_id[expr_id] = fingerprint
                    if binding is not None:
                        references[expr_id] = binding.name
                return fingerprint
            semantic: object = {
                "kind": "signal",
                "path": node.path or "",
                "name": node.name or "",
                "signal_kind": node.signal_kind or "",
                "shape": node.dim or [],
                "dtype": node.dtype or "",
            }
        elif node.kind == "literal":
            semantic = {
                "kind": "literal",
                "shape": node.shape or [],
                "dtype": node.dtype or "",
                "value": node.value,
            }
        elif node.kind == "resource":
            semantic = {
                "kind": "resource",
                "path": node.path or "",
                "resource_kind": node.resource_kind or "",
                "shape": node.shape or [],
            }
        elif node.kind == "index":
            semantic = {
                "kind": "index",
                "items": [
                    {
                        "kind": item.kind,
                        "value": item.value,
                        "start": item.start,
                        "stop": item.stop,
                        "step": item.step,
                    }
                    for item in node.index_items or []
                ],
            }
        elif node.kind == "list":
            semantic = {
                "kind": "list",
                "items": [visit(item) for item in node.items or []],
            }
        elif node.kind == "expr":
            operation = node.op
            if operation is None:
                raise ValueError("Expression node is missing its operation name")
            semantic = {
                "kind": "expr",
                "op": operation,
                "call": None if node.call_json is None else json.loads(node.call_json),
                "shape": node.shape or [],
                "dtype": node.dtype or "",
                "args": [visit(argument) for argument in node.args or []],
                "kwargs": [
                    (name, visit(argument))
                    for name, argument in sorted((node.kwargs or {}).items())
                ],
            }
        else:
            raise ValueError(f"Unknown expression node kind: {node.kind}")

        encoded = json.dumps(
            semantic,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode()
        fingerprint = hashlib.sha256(encoded).hexdigest()

        if node.kind == "expr":
            binding = binding_by_fingerprint.get(fingerprint)
            if binding is None:
                operation = node.op or "expr"
                safe_operation = re.sub(r"[^a-zA-Z0-9_]+", "_", operation).strip("_")
                binding = _ExpressionBinding(
                    name=f"_e{len(bindings):04d}_{safe_operation or 'expr'}",
                    operation=operation,
                    shape=tuple(node.shape or ()),
                    node=node,
                )
                binding_by_fingerprint[fingerprint] = binding
                bindings.append(binding)
            if expr_id is not None:
                references[expr_id] = binding.name

        if expr_id is not None:
            fingerprint_by_expr_id[expr_id] = fingerprint
        return fingerprint

    results: list[_ExpressionResult] = []
    for target, node in roots:
        fingerprint = visit(node)
        binding = binding_by_fingerprint.get(fingerprint)
        results.append(
            _ExpressionResult(
                target=target,
                node=node,
                reference=None if binding is None else binding.name,
            )
        )

    return _ExpressionProgram(
        bindings=tuple(bindings),
        results=tuple(results),
        references=MappingProxyType(references),
    )
