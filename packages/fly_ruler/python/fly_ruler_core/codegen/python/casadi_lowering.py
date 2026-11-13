"""把类型化 FlyRuler 表达式降低为 CasADi SX/MX 源码表达式。

CasADi 刻意与 NumPy/JAX lowerer 分开：它的矩阵按列主序存储，拼接使用
`vertcat`/`horzcat`，归约 API 更小，符号条件也不能当作 Python 布尔值求值。
本文件的每个分支只在 `capabilities.py` 接受该算子之后执行，因此不受支持的算子
不会留下暗示 FlyRuler 无法保证的语义的伪降低代码。
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from math import prod
from typing import cast

import numpy as np

from fly_ruler_core._core import PyExprNode, get_op_spec
from fly_ruler_core.codegen.matrices import _matrix_view, _MatrixView
from fly_ruler_core.model.assets import _PAYLOADS, AssetArrays, _PayloadRef
from fly_ruler_core.model.operators import _call_key

from .expression_program import (
    _build_expression_program,
    _ExpressionProgram,
    _LoweredAssignment,
    _LoweredExpressionProgram,
    _LoweredResult,
)


class _CasADiExpressionLowerer:
    """按 CasADi 语义把表达式 IR 拼成可执行的 Python 源码片段。"""

    assets: AssetArrays | None = None

    alias = "ca"
    """生成源码里 CasADi 使用的固定别名。"""

    imports = "import casadi as ca"

    def initialization_source(self) -> str:
        """降低完成后生成按静态形状共享的求解器初始化。"""
        if not self.linear_solvers:
            return ""
        return "\n".join(
            [
                (
                    "from fly_ruler_core.codegen.casadi.linalg import "
                    "build_linear_solver as _linear_solver"
                ),
                *(
                    f"_SOLVE_{size}_{n_rhs} = _linear_solver({size}, {n_rhs})"
                    for size, n_rhs in sorted(self.linear_solvers)
                ),
            ]
        )

    norm_function = "norm_2"
    """默认范数函数名。"""
    array_function = "vertcat"
    """把标量拼成列向量的构造函数名。"""
    concatenate_function = "vertcat"
    """默认拼接函数名。"""
    where_function = "if_else"
    """符号条件选择函数名，条件为 SX 表达式而非 Python 布尔值。"""

    _BUILTIN_OPS: dict[str, str] = {
        "add": "({} + {})",
        "sub": "({} - {})",
        "mul": "({} * {})",
        "truediv": "({} / {})",
        "matmul": "{}.mtimes({}, {})",
        "neg": "(-{})",
    }

    _CASADI_NAME_MAP: dict[str, str] = {
        "abs": "fabs",
        "maximum": "fmax",
        "minimum": "fmin",
        "max_reduce": "mmax",
        "min_reduce": "mmin",
        "hadamard": "times",
        "greater_than": "gt",
        "less_than": "lt",
        "greater_equal": "ge",
        "less_equal": "le",
    }

    _alias = alias

    def __init__(self) -> None:
        """准备每次生成器独占的资源几何索引；不缓存运行期查询。"""
        self.literal_keys: frozenset[str] = frozenset()
        self.matrix_shapes: dict[str, tuple[int, int]] = {}
        self.sparse_shapes: dict[str, tuple[int, int]] = {}
        self.matrix_views: dict[str, _MatrixView | None] = {}
        self.cubic_axes: dict[str, tuple[str, tuple[str, ...]]] = {}
        self.linear_solvers: set[tuple[int, int]] = set()

    def matrix_result(self, path: str, code: str) -> str:
        """保持逻辑矩阵秩，稀疏资源从已预排CSC的系数构造。"""
        if path in self.sparse_shapes:
            return f"_MATRICES[{path!r}].construct({code})"
        if path in self.matrix_shapes:
            rows, cols = self.matrix_shapes[path]
            return f"ca.reshape({code}, {cols}, {rows}).T"
        return code

    def literal(self, value: object) -> str:
        """把 Python 字面量降为 CasADi 源码，不导入 CasADi。

        Args:
            value: 布尔、整数、字符串、浮点、数组或其它 `ca.DM` 接受的值。

        Returns:
            构造该字面量的源码片段。
        """
        if _PAYLOADS.is_ref(value):
            key = cast(_PayloadRef, value)["asset_key"]
            if key in self.literal_keys:
                return f"_LITERAL_ASSETS[{key!r}]"
        if _PAYLOADS.is_external(value):
            return self.parameter_value(value)
        if _PAYLOADS.is_ref(value):
            value = _PAYLOADS.resolve(value, assets=self.assets)
        if isinstance(value, bool | int | str):
            return repr(value)
        if isinstance(value, float):
            return f"ca.DM({value!r})"
        if isinstance(value, np.ndarray):
            value = value.tolist()
        return f"ca.DM({value!r})"

    def parameter_value(self, value: object) -> str:
        """降低内联参数或外部 payload 引用。

        Args:
            value: 内联参数值，或指向外部数组的 payload 引用。

        Returns:
            字面量源码，或读取外部数组的加载表达式。
        """
        if _PAYLOADS.is_external(value):
            key = cast(_PayloadRef, value)["asset_key"]
            return f"ca.DM(_load_payload_array({key!r}))"
        return self.literal(value)

    def resource_array(
        self,
        value: object,
        *,
        reshape: str | None = None,
        inline_value: object | None = None,
    ) -> str:
        """为 CasADi 插值模板降低数值资源数据。

        CasADi 插值构造器接收普通 Python 数值列表，不接收符号 `DM` 值，因此外部
        数组保留为加载表达式，内联数组在这里解析并展平。

        Args:
            value: 资源数组值，或指向外部数组的 payload 引用。
            reshape: 外部数组读取后应用的形状源码，默认 `None` 表示不重塑。
            inline_value: 内联资源值；默认从 `value` 解析；调用方已准备好时直接使用。

        Returns:
            资源数组的源码表达式。
        """
        if _PAYLOADS.is_external(value):
            key = cast(_PayloadRef, value)["asset_key"]
            expression = f"_load_payload_array({key!r})"
            return f"{expression}.reshape({reshape})" if reshape else expression
        resolved = (
            inline_value
            if inline_value is not None
            else _PAYLOADS.resolve(value, assets=self.assets)
        )
        return repr(np.asarray(resolved, dtype=float).reshape(-1).tolist())

    def array_from_scalars(self, items: list[str]) -> str:
        """把标量源码表达式拼成 CasADi 列向量。

        Args:
            items: 各分量的源码表达式。

        Returns:
            构造列向量的源码片段。
        """
        return f"ca.vertcat({', '.join(items)})"

    def zeros(self, shape: str) -> str:
        """按 CasADi 的显式矩阵维度创建零值。

        Args:
            shape: 形状源码，例如 `"(3,)"` 或 `"(2, 3)"`。

        Returns:
            零矩阵的源码片段。
        """
        dims = self._shape_dims(shape)
        if dims is None:
            return f"ca.DM.zeros({shape})"
        casadi_shape = f"{dims[0]}, 1" if len(dims) == 1 else ", ".join(dims)
        return f"ca.DM.zeros({casadi_shape})"

    def flatten_storage(self, expression: str) -> str:
        """把 CasADi 列主序矩阵转成 FlyRuler 的行主序存储。

        Args:
            expression: 待展平的 CasADi 源码表达式。

        Returns:
            转置后按列优先展平的源码片段。
        """
        return f"ca.vec(({expression}).T)"

    def flatten_output(self, expression: str, size: int, shape: list[int]) -> str:
        """把单个路由输出打包进公开的扁平行主序向量。

        CasADi 标量不总能提供 `.T`，矩阵则可以，因此先用 `vertcat` 归一化
        标量与向量输出；矩阵在 reshape 前转置，外部顺序因此保持行主序。

        Args:
            expression: 待打包的输出表达式。
            size: 打包后的元素个数。
            shape: 输出的逻辑形状，长度大于 1 表示矩阵。

        Returns:
            reshape 成 `(size, 1)` 的源码片段。
        """
        if len(shape) > 1:
            return f"ca.reshape(({expression}).T, {size}, 1)"
        return f"ca.reshape(ca.vertcat({expression}), {size}, 1)"

    def reshape_storage(self, expression: str, shape: str) -> str:
        """把 FlyRuler 行主序存储还原成自然的 CasADi 矩阵。

        Args:
            expression: 待重塑的源码表达式。
            shape: 目标形状源码。

        Returns:
            重塑后的源码片段。
        """
        dims = self._shape_dims(shape)
        flat = self.flatten_storage(f"ca.vertcat({expression})")
        if dims is None:
            return f"ca.reshape({flat}, {shape})"
        if len(dims) == 1:
            return f"ca.reshape({flat}, {dims[0]}, 1)"
        rows, cols = dims
        return f"ca.reshape({flat}, {cols}, {rows}).T"

    def concatenate(self, parts: str, axis: int = 0) -> str:
        """用垂直或水平拼接合并 CasADi 存储片段。

        Args:
            parts: 已写好的参数列表源码，例如 `"a, b"`。
            axis: 拼接轴，默认 0 使用 `vertcat`，其余取值使用 `horzcat`。

        Returns:
            拼接调用的源码片段。
        """
        function = "vertcat" if axis == 0 else "horzcat"
        return f"ca.{function}(*{parts})"

    @staticmethod
    def _shape_dims(shape: str) -> list[str] | None:
        """解析类型化 Rust plan 写出的具体元组形状。"""
        text = shape.strip()
        if not (text.startswith("(") and text.endswith(")")):
            return None
        parts = [part.strip() for part in text[1:-1].split(",") if part.strip()]
        if not parts or any(not part.lstrip("-").isdigit() for part in parts):
            return None
        return parts

    def lower_program(
        self,
        roots: Sequence[tuple[str, PyExprNode]],
        var_env: dict[str, str],
        *,
        program: _ExpressionProgram | None = None,
    ) -> _LoweredExpressionProgram:
        """把一个 Block phase 的全部根表达式降低为共享 SSA 程序。

        Args:
            roots: 目标名与根表达式节点的二元组序列。
            var_env: 变量路径到源码表达式的映射。

        Returns:
            含赋值序列与结果序列的降低后程序。
        """
        if program is None:
            program = _build_expression_program(roots)
        assignments: list[_LoweredAssignment] = []
        # key 只在本 Block phase 内有效：几何身份与 SSA 坐标引用共同决定复用。
        # 每个 RHS/RK4 stage 仍调用自己的函数，不保存坐标或运行期数组。
        prepared: dict[tuple[str, str], str] = {}
        for binding in program.bindings:
            node = binding.node
            resource = (node.kwargs or {}).get("resource")
            path = resource.path if resource is not None else None
            if binding.operation == "resource_call" and path in self.cubic_axes:
                safe_name, groups = self.cubic_axes[path]
                parts: list[str] = []
                for group, coordinate in zip(groups, node.args or [], strict=True):
                    code = self.lower_expr(coordinate, var_env, program.references)
                    key = (group, code)
                    if key not in prepared:
                        name = f"_cubic_axis_{len(prepared)}"
                        prepared[key] = name
                        assignments.append(
                            _LoweredAssignment(
                                name=name,
                                operation="cubic_axis",
                                shape=(5,),
                                code=f"_CUBIC_AXES[{group!r}](ca.vertcat({code}))",
                            )
                        )
                    parts.append(prepared[key])
                code = self.matrix_result(
                    path, f"_RESOURCE_FN_{safe_name}(ca.vertcat({', '.join(parts)}))"
                )
            else:
                code = self.lower_expr(
                    node, var_env, program.references, expand_expr_id=node.expr_id
                )
            assignments.append(
                _LoweredAssignment(
                    name=binding.name,
                    operation=binding.operation,
                    shape=binding.shape,
                    code=code,
                )
            )
        results = tuple(
            _LoweredResult(
                target=result.target,
                code=(
                    result.reference
                    if result.reference is not None
                    else self.lower_expr(result.node, var_env, program.references)
                ),
            )
            for result in program.results
        )
        return _LoweredExpressionProgram(
            assignments=tuple(assignments), results=results
        )

    def lower_expr(
        self,
        node: PyExprNode,
        var_env: dict[str, str],
        references: Mapping[str, str] | None = None,
        *,
        expand_expr_id: str | None = None,
    ) -> str:
        """把单个类型化 IR 节点递归降低为 CasADi 源码。

        CasADi 的矩阵存储、拼接、归约与符号控制流语义与 NumPy/JAX 不同，因此这里
        单独维护节点分发，让这些转换直接可见，无需跟随继承钩子。

        Args:
            node: 待降低的表达式节点。
            var_env: 变量路径到源码表达式的映射。
            references: 已降低公共子表达式的缓存，默认 `None` 表示不使用。
            expand_expr_id: 需要强制展开而不是引用缓存的表达式 id，默认 `None`。

        Returns:
            该节点的 CasADi 源码表达式。

        Raises:
            KeyError: 信号节点在 `var_env` 中找不到映射。
            ValueError: 整数索引缺值、节点类型未知、表达式缺少算子，或
                `resource_call` 没有资源声明。
        """
        if (
            references is not None
            and node.expr_id is not None
            and node.expr_id != expand_expr_id
            and node.expr_id in references
        ):
            return references[node.expr_id]

        def lower(child: PyExprNode) -> str:
            """在本次变量和 SSA 引用环境中递归降低子节点。"""
            return self.lower_expr(child, var_env, references)

        if node.kind == "signal":
            path = node.path or ""
            name = node.name or ""
            if path and path in var_env:
                return var_env[path]
            if name and name in var_env:
                return var_env[name]
            if node.expr is not None:
                return lower(node.expr)
            raise KeyError(f"No variable mapping for signal '{path or name}'")
        if node.kind == "literal":
            return (
                f"{self._alias}.DM([])"
                if node.value is None
                else self.literal(node.value)
            )
        if node.kind == "list":
            items = node.items or []
            if not items:
                return f"{self._alias}.DM([])"
            values = ", ".join(lower(item) for item in items)
            return f"{self._alias}.vertcat({values})"
        if node.kind == "index":
            selectors: list[str] = []
            for item in node.index_items or []:
                if item.kind == "integer":
                    if item.value is None:
                        raise ValueError("Integer index is missing its value")
                    selectors.append(str(item.value))
                else:
                    start = "" if item.start is None else str(item.start)
                    stop = "" if item.stop is None else str(item.stop)
                    step = "" if item.step is None else f":{item.step}"
                    selectors.append(f"{start}:{stop}{step}")
            return ", ".join(selectors)
        if node.kind == "resource":
            return f"_RESOURCES[{(node.path or '')!r}]"
        if node.kind != "expr":
            raise ValueError(f"Unknown expression node kind: {node.kind}")

        op = node.op
        if op is None:
            raise ValueError("Expr node has no op")

        # --- const（常量）---
        if op == "time":
            return "t"

        if op == "const":
            node_args = node.args
            if node_args:
                val = node_args[0].value
                if val is not None:
                    return self.literal(val)
            return f"{self._alias}.DM(0.0)"

        # -- 具有特殊语法的内置运算 ---
        if op in self._BUILTIN_OPS:
            args_lowered = [lower(a) for a in (node.args or [])]
            tmpl = self._BUILTIN_OPS[op]
            if op == "matmul":
                if (
                    _matrix_view(
                        (node.args or [])[0], self.sparse_shapes, self.matrix_views
                    )
                    is not None
                ):
                    # 资源已经是CSC；不要为消除稠密参数转置而重排稀疏系数。
                    return f"ca.mtimes({args_lowered[0]}, {args_lowered[1]})"
                # FlyRuler 的扁平 ABI 为行主序。用 (B.T @ A.T).T 消除
                # 参数恢复时的整矩阵转置，保留零拷贝 reshape 和矩阵乘法。
                return (
                    f"ca.mtimes(ca.transpose({args_lowered[1]}), "
                    f"ca.transpose({args_lowered[0]})).T"
                )
            return tmpl.format(*args_lowered)

        # --- pow（幂）---
        if op == "pow":
            args_lowered = [lower(a) for a in (node.args or [])]
            return f"{self._alias}.power({args_lowered[0]}, {args_lowered[1]})"

        # --- getitem（下标取值）---
        if op == "getitem":
            node_args = node.args or []
            args_lowered = [lower(a) for a in node_args]
            if node_args and (node_args[0].dim or node_args[0].shape) == [1]:
                return args_lowered[0]
            source_shape = node_args[0].dim or node_args[0].shape or []
            index_node = node_args[1] if len(node_args) > 1 else None
            if (
                len(source_shape) == 2
                and index_node is not None
                and index_node.kind == "index"
                and len(index_node.index_items or []) == 1
            ):
                return f"{args_lowered[0]}[{args_lowered[1]}, :]"
            return f"{args_lowered[0]}[{args_lowered[1]}]"

        if op == "get_at":
            args_lowered = [lower(a) for a in (node.args or [])]
            return f"({args_lowered[0]})[{args_lowered[1]}]"

        # --- transpose（转置）---
        if op == "transpose":
            args_lowered = [lower(a) for a in (node.args or [])]
            return f"{args_lowered[0]}.T"

        # CasADi 没有 zeros_like/ones_like 函数。用代数方式构造
        # 既保留精确的符号形状，又避免在 Python 中检查 SX 的具体取值，
        # 这对持久化符号图是必需的。
        if op in ("zeros_like", "ones_like"):
            value = lower((node.args or [])[0])
            return f"(0 * ({value}))" if op == "zeros_like" else f"(0 * ({value}) + 1)"

        # 仅按形状创建矩阵必须使用 CasADi 具体的矩阵构造器。
        # `ca.zeros/ones/eye` 不是模块级函数，若把这些运算交给通用的
        # 注册名回退路径，失败只会在生成的模块首次执行时
        # 才暴露。
        if op in ("zeros", "ones", "eye"):
            shape = node.dim or node.shape or [1]
            rows = int(shape[0])
            cols = int(shape[1]) if len(shape) == 2 else 1
            if op == "eye":
                return f"ca.DM.eye({rows})"
            return f"ca.DM.{op}({rows}, {cols})"

        # --- reshape（重整形）---
        if op == "reshape":
            args = node.args or []
            args_lowered = [lower(a) for a in args]
            if len(args_lowered) >= 2:
                shape_node = args[1]
                if shape_node is not None:
                    shape_value = shape_node.value
                    if isinstance(shape_value, list):
                        return self.reshape_storage(
                            args_lowered[0],
                            repr(tuple(int(v) for v in shape_value)),
                        )
                    if isinstance(shape_value, tuple):
                        return self.reshape_storage(args_lowered[0], repr(shape_value))
                return self.reshape_storage(args_lowered[0], args_lowered[1])

        if op in ("squeeze", "unsqueeze", "expand_dims"):
            value = lower((node.args or [])[0])
            target_shape = node.dim or node.shape or [1]
            return self.reshape_storage(
                value, repr(tuple(int(size) for size in target_shape))
            )

        if op == "call":
            if node.call_json is None:
                raise ValueError("User call is missing its specification")
            specification = cast(dict[str, object], json.loads(node.call_json))
            key = _call_key(specification)
            arguments = ", ".join(
                self.lower_expr(arg, var_env, references) for arg in node.args or []
            )
            return f"_CALLS[{key!r}]({arguments})"

        # --- resource_call（资源调用）---
        if op in ("solve", "inv"):
            operands = node.args or []
            shape = operands[0].dim or operands[0].shape or [1]
            size = shape[0]
            if op == "solve":
                rhs_shape = operands[1].dim or operands[1].shape or [1]
                n_rhs = rhs_shape[1] if len(rhs_shape) == 2 else 1
                rhs = lower(operands[1])
            else:
                n_rhs = size
                rhs = f"ca.DM.eye({size})"
            self.linear_solvers.add((size, n_rhs))
            return f"_SOLVE_{size}_{n_rhs}({lower(operands[0])}, {rhs})"

        if op == "resource_call":
            resource_node = (node.kwargs or {}).get("resource")
            if resource_node is None or resource_node.kind != "resource":
                raise ValueError(
                    "resource_call requires a resource declaration in kwargs."
                )
            arguments = ", ".join(lower(argument) for argument in (node.args or []))
            return self.matrix_result(
                resource_node.path or "",
                f"_RESOURCES[{(resource_node.path or '')!r}]([{arguments}])",
            )

        # --- vector / matrix / scalar / flatten / concatenate / stack（拼接/堆叠）---
        if op in ("vector", "matrix", "scalar", "flatten", "concatenate", "stack"):
            args_lowered = [lower(a) for a in (node.args or [])]
            if not args_lowered:
                return f"{self._alias}.DM([])"
            if op == "vector":
                return f"{self._alias}.vec({self._alias}.vertcat({args_lowered[0]}))"
            if op == "matrix":
                first = (node.args or [])[0]
                if first is not None and first.kind == "literal":
                    literal_value = first.value
                    if _PAYLOADS.is_ref(literal_value):
                        return args_lowered[0]
                    if (
                        isinstance(literal_value, list)
                        and literal_value
                        and all(isinstance(row, list) for row in literal_value)
                    ):
                        return args_lowered[0]
                if first is not None and first.kind == "list":
                    items = first.items or []
                    n_rows = len(items)
                    if n_rows > 0:
                        return self.reshape_storage(
                            f"{self._alias}.vertcat({args_lowered[0]})",
                            f"({n_rows}, -1)",
                        )
                return self.reshape_storage(
                    f"{self._alias}.vertcat({args_lowered[0]})", "(-1, 1)"
                )
            if op == "scalar":
                return f"{self._alias}.DM({args_lowered[0]})"
            if op == "flatten":
                return self.flatten_storage(args_lowered[0])
            if op == "concatenate":
                first = (node.args or [])[0]
                if first is not None and first.kind == "list":
                    items = first.items or []
                    lowered = [lower(item) for item in items]
                    if lowered:
                        axis_node = (node.kwargs or {}).get("axis")
                        axis = axis_node.value if axis_node is not None else 0
                        if axis in (1, -1):
                            return f"{self._alias}.horzcat({', '.join(lowered)})"
                        return f"{self._alias}.vertcat({', '.join(lowered)})"
                    return f"{self._alias}.DM([])"
                return f"{self._alias}.vertcat({args_lowered[0]})"
            if op == "stack":
                first = (node.args or [])[0]
                if first is not None and first.kind == "list":
                    items = first.items or []
                    lowered = [lower(item) for item in items]
                    if lowered:
                        axis_node = (node.kwargs or {}).get("axis")
                        axis = axis_node.value if axis_node is not None else 0
                        if axis in (1, -1):
                            return f"{self._alias}.horzcat({', '.join(lowered)})"
                        item_shape = items[0].dim or items[0].shape or []
                        if len(item_shape) == 1 and item_shape != [1]:
                            return f"{self._alias}.horzcat({', '.join(lowered)}).T"
                        return f"{self._alias}.vertcat({', '.join(lowered)})"
                    return f"{self._alias}.DM([])"
                return f"{self._alias}.horzcat({args_lowered[0]})"

        if op == "clip":
            args_lowered = [lower(a) for a in (node.args or [])]
            if len(args_lowered) == 3:
                x, lower_bound, upper = args_lowered
                return (
                    f"{self._alias}.fmax("
                    f"{self._alias}.fmin({x}, {upper}), {lower_bound})"
                )
            return f"{self._alias}.DM([])"

        if op == "norm":
            args_lowered = [lower(a) for a in (node.args or [])]
            ord_node = (node.kwargs or {}).get("ord")
            if (
                ord_node is not None
                and ord_node.kind == "literal"
                and ord_node.value is not None
            ):
                ord_val = ord_node.value
                if isinstance(ord_val, int | float):
                    if ord_val == 1:
                        return f"ca.norm_1({args_lowered[0]})"
                    if ord_val == 2:
                        return f"ca.norm_2({args_lowered[0]})"
                if isinstance(ord_val, str) and ord_val.lower() in ("fro", "frobenius"):
                    return f"ca.norm_fro({args_lowered[0]})"
            return f"ca.norm_2({args_lowered[0]})"

        if op in (
            "sum",
            "mean",
            "prod",
            "max_reduce",
            "min_reduce",
            "argmax",
            "argmin",
        ):
            return self._lower_reduction(op, node, var_env, references)

        if op == "radians":
            args_lowered = [lower(a) for a in (node.args or [])]
            return f"({args_lowered[0]} * ca.pi / 180.0)"
        if op == "degrees":
            args_lowered = [lower(a) for a in (node.args or [])]
            return f"({args_lowered[0]} * 180.0 / ca.pi)"

        if op in {
            "smooth_abs",
            "smooth_norm",
            "smooth_positive",
            "smooth_clip",
            "regularized_divide",
            "smooth_sqrt",
        }:
            regularized_args = [lower(argument) for argument in (node.args or [])]
            if op == "smooth_abs":
                return (
                    f"ca.sqrt(({regularized_args[0]}) ** 2"
                    f" + ({regularized_args[1]}) ** 2)"
                )
            if op == "smooth_norm":
                return (
                    f"ca.sqrt(ca.sumsqr({regularized_args[0]})"
                    f" + ({regularized_args[1]}) ** 2)"
                )
            if op == "smooth_positive":
                smooth_abs = (
                    f"ca.sqrt(({regularized_args[0]}) ** 2"
                    f" + ({regularized_args[1]}) ** 2)"
                )
                return f"(0.5 * (({regularized_args[0]}) + {smooth_abs}))"
            if op == "smooth_clip":
                low_delta = f"(({regularized_args[0]}) - ({regularized_args[1]}))"
                high_delta = f"(({regularized_args[0]}) - ({regularized_args[2]}))"
                low_positive = (
                    f"0.5 * ({low_delta} + ca.sqrt({low_delta} ** 2"
                    f" + ({regularized_args[3]}) ** 2))"
                )
                high_positive = (
                    f"0.5 * ({high_delta} + ca.sqrt({high_delta} ** 2"
                    f" + ({regularized_args[3]}) ** 2))"
                )
                return f"(({regularized_args[1]}) + {low_positive} - {high_positive})"
            if op == "regularized_divide":
                return (
                    f"((({regularized_args[0]}) * ({regularized_args[1]})) / "
                    f"(({regularized_args[1]}) ** 2"
                    f" + ({regularized_args[2]}) ** 2))"
                )
            positive = (
                f"0.5 * (({regularized_args[0]}) + ca.sqrt("
                f"({regularized_args[0]}) ** 2"
                f" + ({regularized_args[1]}) ** 2))"
            )
            return f"ca.sqrt({positive})"

        spec = get_op_spec(op)
        target = spec.backend_name or spec.name
        target = self._CASADI_NAME_MAP.get(target, target)

        args_lowered = [lower(a) for a in (node.args or [])]
        kwargs_lowered = {k: lower(v) for k, v in (node.kwargs or {}).items()}

        all_args = args_lowered + [f"{k}={v}" for k, v in kwargs_lowered.items()]
        return f"{self._alias}.{target}({', '.join(all_args)})"

    def _lower_reduction(
        self,
        op: str,
        node: PyExprNode,
        var_env: dict[str, str],
        references: Mapping[str, str] | None,
    ) -> str:
        """降低 sum、mean、prod、max_reduce、min_reduce 与 argmax/argmin 族算子。

        Args:
            op: 算子名。
            node: 表达式节点，携带参数与 `axis` 关键字。
            var_env: 变量路径到源码表达式的映射。
            references: 已降低公共子表达式的缓存。

        Returns:
            CasADi 源码表达式。

        Raises:
            NotImplementedError: CasADi 的 mmax/mmin 不支持带 `axis` 的归约，
                也没有内置的 argmax/argmin。
        """

        def lower(child: PyExprNode) -> str:
            """沿用归约所在作用域的变量与引用，避免递归时丢失公共子表达式。"""
            return self.lower_expr(child, var_env, references)

        args_lowered = [lower(a) for a in (node.args or [])]
        axis_node = (node.kwargs or {}).get("axis")

        axis: int | None = None
        if axis_node is not None and axis_node.kind == "literal":
            val = axis_node.value
            if val is None or (isinstance(val, list) and len(val) == 0):
                axis = None
            elif isinstance(val, int | float):
                axis = int(val)

        if op == "sum":
            if axis is None:
                return f"ca.sum1(ca.vec({args_lowered[0]}))"
            if axis == 0:
                return f"ca.sum1({args_lowered[0]}).T"
            return f"ca.sum2({args_lowered[0]})"

        if op == "mean":
            if axis is None:
                value = args_lowered[0]
                return f"(ca.sum1(ca.vec({value})) / ca.numel({value}))"
            if axis == 0:
                return f"(ca.sum1({args_lowered[0]}).T / ({args_lowered[0]}).size1())"
            return f"(ca.sum2({args_lowered[0]}) / ({args_lowered[0]}).size2())"

        if op in ("max_reduce", "min_reduce"):
            fn = "ca.mmax" if op == "max_reduce" else "ca.mmin"
            if axis is not None:
                raise NotImplementedError(
                    f"CasADi backend does not support {op}() with axis={axis}. "
                    "CasADi mmax/mmin only support global (axis=None) reduction."
                )
            return f"{fn}({args_lowered[0]})"

        if op == "prod":
            # CasADi 没有乘积归约。输入形状在编译计划中已经固定，
            # 因此直接生成精确的有限次乘法，而不再使用旧的
            # exp(sum(log(x))) 近似——那种近似会改变符号、
            # 误处理零值并破坏导数。
            source_node = (node.args or [])[0]
            shape = source_node.dim or source_node.shape or [1]
            source = args_lowered[0]
            if axis is None or len(shape) == 1:
                flat = self.flatten_storage(source)
                factors = [f"({flat})[{index}]" for index in range(prod(shape))]
                return "(" + " * ".join(factors) + ")"
            rows, cols = int(shape[0]), int(shape[1])
            if axis == 0:
                values = [
                    "("
                    + " * ".join(f"({source})[{row}, {col}]" for row in range(rows))
                    + ")"
                    for col in range(cols)
                ]
            else:
                values = [
                    "("
                    + " * ".join(f"({source})[{row}, {col}]" for col in range(cols))
                    + ")"
                    for row in range(rows)
                ]
            return f"ca.vertcat({', '.join(values)})"

        raise NotImplementedError(
            f"CasADi backend does not support {op}(). "
            "CasADi has no built-in argmax/argmin function."
        )
