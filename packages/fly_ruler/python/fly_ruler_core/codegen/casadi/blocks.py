"""在现有局部 SSA 上选择 Block 表示并构造最小依赖的函数边界。"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from math import prod
from typing import TYPE_CHECKING, Callable, Literal, cast

from fly_ruler_core._core import PyExprNode
from fly_ruler_core.codegen.errors import BackendCapabilityError
from fly_ruler_core.codegen.options import CasadiOptions
from fly_ruler_core.codegen.python.expression_program import (
    _BlockVariant,
    _ExpressionProgram,
    _LoweredExpressionProgram,
)
from fly_ruler_core.codegen.python.templates import _render

if TYPE_CHECKING:
    import casadi as ca


_BUDGET = 1024
_INLINE_SX_COST = 32
_PROTECTED = frozenset(
    {
        "matmul",
        "solve",
        "inv",
        "resource_call",
        "scan",
        "fold",
        "loop",
        "integrate",
        "system_jacobian",
    }
)
_INDEXING = frozenset(
    {
        "const",
        "time",
        "getitem",
        "transpose",
        "reshape",
        "squeeze",
        "unsqueeze",
        "expand_dims",
        "vector",
        "matrix",
        "scalar",
        "flatten",
        "concatenate",
        "stack",
        "zeros",
        "ones",
        "eye",
    }
)
_ELEMENTWISE = frozenset(
    {
        "add",
        "sub",
        "mul",
        "truediv",
        "neg",
        "pow",
        "sin",
        "cos",
        "tan",
        "asin",
        "acos",
        "asinh",
        "acosh",
        "atanh",
        "atan",
        "atan2",
        "sinh",
        "cosh",
        "tanh",
        "exp",
        "log",
        "log10",
        "sqrt",
        "abs",
        "sign",
        "floor",
        "ceil",
        "round",
        "maximum",
        "minimum",
        "greater_than",
        "less_than",
        "greater_equal",
        "less_equal",
        "equal",
        "not_equal",
        "logical_and",
        "logical_or",
        "logical_not",
        "where",
        "clip",
        "hadamard",
        "zeros_like",
        "ones_like",
        "radians",
        "degrees",
    }
)
# 没有 SX 能力声明的回调不能因显式 sx 而偷偷回退。
_SX_UNSUPPORTED = frozenset({"call", "get_at", "system_jacobian"})


@dataclass(frozen=True)
class _BlockDecision:
    """一个完整 Block 路径的实际 SX/MX 选择及来源、成本、预算与裁切诊断。"""

    path: str
    mode: Literal["mx", "sx"]
    source: str
    reason: str
    cost: int | None
    pruned: bool = False
    budget: int = _BUDGET

    def details(self) -> dict[str, str | int | float | bool]:
        """投影终端事件所需的标量诊断字段；未知成本以负一表示。"""
        return {
            "path": self.path,
            "mode": self.mode,
            "source": self.source,
            "reason": self.reason,
            "cost": -1 if self.cost is None else self.cost,
            "budget": self.budget,
            "pruned": self.pruned,
        }


def _choose_block(
    path: str,
    programs: Sequence[_ExpressionProgram],
    options: CasadiOptions,
) -> _BlockDecision:
    """各阶段内部先 CSE，再累加实际阶段的预计标量工作量。"""
    operations = {
        binding.operation for program in programs for binding in program.bindings
    }
    forced = options.overrides.get(path)
    source = "override" if forced is not None else "default"
    if forced is None and options.block_mode != "auto":
        forced = options.block_mode
    unsupported = operations & _SX_UNSUPPORTED
    if forced == "sx" and unsupported:
        operation = sorted(unsupported)[0]
        raise BackendCapabilityError(
            backend="casadi",
            operation=operation,
            path=path,
            reason=(
                "explicit SX Block mode requires a declared "
                "SX-generatable implementation"
            ),
        )
    cost = 0
    unknown = False
    for program in programs:
        for binding in program.bindings:
            op, size = binding.operation, prod(binding.shape)
            if op in _INDEXING:
                continue
            if op in _ELEMENTWISE:
                cost += size * (2 if op == "clip" else 1)
            elif op == "matmul":
                arguments = binding.node.args or []
                left = _node_shape(arguments[0]) if arguments else ()
                if left:
                    cost += size * max(0, 2 * left[-1] - 1)
                else:
                    unknown = True
            elif op in {"sum", "mean", "prod", "max_reduce", "min_reduce"}:
                args = binding.node.args or []
                count = prod(_node_shape(args[0])) if args else 0
                cost += max(0, count - size) + (size if op == "mean" else 0)
            else:
                unknown = True
    estimate = None if unknown else cost
    if forced is not None:
        return _BlockDecision(path, forced, source, "explicit representation", estimate)
    protected = operations & _PROTECTED
    if protected:
        return _BlockDecision(
            path, "mx", "auto", "protected: " + ", ".join(sorted(protected)), estimate
        )
    if unknown:
        return _BlockDecision(
            path, "mx", "auto", "unknown scalar cost or SX capability", None
        )
    return _BlockDecision(
        path,
        "sx" if cost <= _BUDGET else "mx",
        "auto",
        "within scalar budget" if cost <= _BUDGET else "scalar budget exceeded",
        cost,
    )


def _node_shape(node: PyExprNode) -> tuple[int, ...]:
    """从 Signal 的 dim 或普通表达式的 shape 读取静态逻辑形状，标量返回空元组。"""
    return tuple((node.dim if node.kind == "signal" else node.shape) or ())


@dataclass(frozen=True)
class _KernelArgument:
    """阶段内核的符号参数名、外部访问表达式及扁平元素数。"""

    symbol: str
    access: str
    size: int


@dataclass(frozen=True)
class _KernelBinding:
    """内核依赖访问位置与其绑定值代码，不拥有数值数组。"""

    access: str
    value: str


@dataclass(frozen=True)
class _KernelResult:
    """内核结果的赋值目标和恢复逻辑形状所用代码。"""

    target: str
    reshape: str


@dataclass(frozen=True)
class _KernelPhase:
    """一个阶段的有序参数、绑定、结果与内核初始化选择。"""

    arguments: tuple[_KernelArgument, ...]
    bindings: tuple[_KernelBinding, ...]
    results: tuple[_KernelResult, ...]
    kernel_name: str
    initialize: bool


@dataclass(frozen=True)
class _KernelVariant:
    """同一 Block 阶段变体的两阶段表达式程序及其独立参数布局。"""

    suffix: str
    phase1_program: _LoweredExpressionProgram
    phase2_program: _LoweredExpressionProgram
    phase1_context: _KernelPhase
    phase2_context: _KernelPhase


@dataclass(frozen=True)
class _RenderedBlock:
    """本次 Block 渲染交付的源码和初始化片段，不保存在可复用分析对象中。"""

    source: str
    initializers: tuple[str, ...]


@dataclass
class _BlockCompilation:
    """同一 plan 的 CasADi 表示、阶段依赖与函数体共享计划。

    canonical 与 fused 渲染复用决策；每次渲染只重建其源码依赖，不缓存运行值。
    """

    options: CasadiOptions
    native_resources: bool = False
    _decisions: dict[str, _BlockDecision] = field(default_factory=dict, init=False)

    def validate_paths(self, block_paths: Sequence[str]) -> None:
        """核对精确覆盖路径确实属于声明 Block，未知路径带后端能力上下文报错。"""
        for path in self.options.overrides:
            if path not in block_paths:
                raise BackendCapabilityError(
                    backend="casadi",
                    operation="block_mode",
                    path=path,
                    reason=(
                        "override must identify an existing Block, "
                        "not a System or subtree"
                    ),
                )

    def begin_render(self, options: CasadiOptions) -> None:
        """核对渲染请求与分析时固定的 CasADi 表示策略一致。"""
        if options != self.options:
            raise ValueError("Analysis belongs to a different CasADi Block policy")

    def finish(self, query_paths: Sequence[str]) -> tuple[_BlockDecision, ...]:
        """补齐查询 Block 的实际表示决策，拒绝强制 SX 的不支持路径。"""
        for path in query_paths:
            requested = self.options.overrides.get(path, self.options.block_mode)
            if requested == "sx":
                raise BackendCapabilityError(
                    backend="casadi",
                    operation="system_jacobian",
                    path=path,
                    reason="system Jacobian assembly requires an MX Block",
                )
            self._decisions[path] = _BlockDecision(
                path,
                "mx",
                "override"
                if path in self.options.overrides
                else ("auto" if requested == "auto" else "default"),
                "protected: system_jacobian",
                None,
            )
        for path, mode in self.options.overrides.items():
            if path not in self._decisions:
                self._decisions[path] = _BlockDecision(
                    path, mode, "override", "pruned", 0, True
                )
        return tuple(value for _, value in sorted(self._decisions.items()))

    def render_block(
        self,
        path: str,
        safe_name: str,
        variants: Sequence[_BlockVariant],
        var_env: Mapping[str, str],
    ) -> _RenderedBlock:
        """为选定的 Block 阶段变体生成源码与初始化片段，复用已固定的表示决策。"""
        programs = [
            phase.expression
            for variant in variants
            for phase in (variant.phase1, variant.phase2)
            if phase.roots
        ]
        decision = self._decisions.get(path)
        if decision is None:
            decision = _choose_block(path, programs, self.options)
            self._decisions[path] = decision
        kernels: dict[
            tuple[_LoweredExpressionProgram, tuple[_KernelArgument, ...]], str
        ] = {}
        rendered: list[_KernelVariant] = []
        initializers: list[str] = []
        for variant in variants:
            contexts = []
            for name, phase in (("phase1", variant.phase1), ("phase2", variant.phase2)):
                own_name = f"_block_{safe_name}{variant.suffix}__{name}"
                arguments, bindings, results = _phase_dependencies(phase.roots, var_env)
                key = (phase.program, arguments)
                initialize = bool(phase.roots) and key not in kernels
                kernel_name = kernels.setdefault(key, own_name)
                if initialize:
                    initializers.append(own_name)
                contexts.append(
                    _KernelPhase(arguments, bindings, results, kernel_name, initialize)
                )
            rendered.append(
                _KernelVariant(
                    variant.suffix,
                    variant.phase1.program,
                    variant.phase2.program,
                    contexts[0],
                    contexts[1],
                )
            )
        source = _render(
            "casadi_block_functions.jinja2",
            block_path=path,
            safe_name=safe_name,
            function_prefix="block_" + re.sub(r"_+", "_", safe_name).strip("_"),
            variants=rendered,
            casadi_mode=decision.mode,
            block_inline=decision.mode == "mx"
            or decision.cost is None
            or decision.cost <= _INLINE_SX_COST,
            native_resources=self.native_resources,
        )

        return _RenderedBlock(source, tuple(initializers))


def _initialize_block_functions(
    namespace: dict[str, object],
) -> tuple[ca.Function, ...]:
    """执行生成模块唯一的 Block 初始化入口；调用方先绑定用户算子。"""
    initialize = cast(
        "Callable[[], tuple[ca.Function, ...]]", namespace["_initialize_casadi_blocks"]
    )
    return initialize()


def _restore_block_decisions(raw: object) -> tuple[_BlockDecision, ...]:
    """只在持久化/生成源码 seam 将无类型记录还原为决策。"""
    if not isinstance(raw, (list, tuple)):
        raise ValueError("Invalid CasADi Block decision records")
    result = []
    for entry in raw:
        if not isinstance(entry, dict):
            raise ValueError("Invalid CasADi Block decision")
        path, mode, source, reason = (
            entry.get(key) for key in ("path", "mode", "source", "reason")
        )
        cost, budget, pruned = (entry.get(key) for key in ("cost", "budget", "pruned"))
        if not (
            isinstance(path, str)
            and mode in ("mx", "sx")
            and isinstance(source, str)
            and isinstance(reason, str)
            and type(cost) is int
            and type(budget) is int
            and type(pruned) is bool
        ):
            raise ValueError("Invalid CasADi Block decision fields")
        result.append(
            _BlockDecision(
                path,
                cast(Literal["mx", "sx"], mode),
                source,
                reason,
                None if cost == -1 else cost,
                pruned,
                budget,
            )
        )
    return tuple(result)


def _phase_dependencies(
    roots: Sequence[tuple[str, PyExprNode]],
    var_env: Mapping[str, str],
) -> tuple[
    tuple[_KernelArgument, ...], tuple[_KernelBinding, ...], tuple[_KernelResult, ...]
]:
    """按表达式依赖的稳定遍历次序固定内核参数、绑定与结果恢复，不复制模型布局。"""
    dependencies: dict[str, tuple[int, ...]] = {}
    visited: set[tuple[str, str]] = set()

    def visit(node: PyExprNode) -> None:
        """在本阶段按节点身份去重收集外部变量依赖，保留首次出现顺序。"""
        if node.expr_id is not None:
            identity = (node.kind, node.expr_id)
            if identity in visited:
                return
            visited.add(identity)
        if node.kind == "signal":
            key = node.path if node.path in var_env else node.name
            if key in var_env:
                assert key is not None
                dependencies[var_env[key]] = _node_shape(node)
                return
            if node.expr is not None:
                visit(node.expr)
            return
        if node.op == "time":
            dependencies["t"] = ()
        for child in [
            *(node.args or []),
            *(node.kwargs or {}).values(),
            *(node.items or []),
        ]:
            visit(child)

    for _, root in roots:
        visit(root)
    arguments, bindings = [], []
    for index, (access, shape) in enumerate(sorted(dependencies.items())):
        flat = f"_a{index}"
        arguments.append(_KernelArgument(flat, access, prod(shape)))
        bindings.append(_KernelBinding("_" + access, _reshape(flat, shape)))
    return (
        tuple(arguments),
        tuple(bindings),
        tuple(
            _KernelResult(name, _reshape(f"_values[{i}]", _node_shape(node)))
            for i, (name, node) in enumerate(roots)
        ),
    )


def _reshape(flat: str, shape: tuple[int, ...]) -> str:
    """按公开行主序生成矩阵恢复代码；标量和向量无需额外二维重排。"""
    if len(shape) <= 1:
        return flat
    return f"ca.reshape({flat}, {shape[1]}, {shape[0]}).T"
