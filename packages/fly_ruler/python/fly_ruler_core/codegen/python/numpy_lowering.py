"""为高度一致的 NumPy、JAX 与 Torch 方言降低表达式。

三者共享绝大部分降低逻辑，本模块把少量语义差异写成显式别名判断。
这里没有后端子类协议，一个算子的完整源码拼法都能在这一个文件里读完。

Torch 需要两个生成模块里的辅助名字：`_torch_tensor` 把宿主值搬进配置好的
device/dtype，`_torch_stack` 只按张量拼接而不会触发 `torch.tensor([Tensor])`。
构造类算子统一走它们，因此 CUDA 与 float64 这种进程级设置不会在 lowering 里
散落成第二个真值来源。

CasADi 的降低刻意不放在这里，因为它的 API 差异较大：用 `ca.mtimes` 代替 `@`、
用 `ca.vertcat` 代替 `concatenate`、用 `ca.DM`/`ca.SX` 构造字面量等。
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import cast

import numpy as np

from ..._core import PyExprNode, get_op_spec
from ...payloads import PAYLOADS, PayloadRef
from ..matrices import MatrixView, matrix_view
from .expression_program import (
    ExpressionProgram,
    LoweredAssignment,
    LoweredExpressionProgram,
    LoweredResult,
    build_expression_program,
)


class NumPyLikeExpressionLowerer:
    """把类型化表达式节点降低为 NumPy、JAX 或 Torch 源码。"""

    alias: str
    """生成源码里使用的后端别名，取值 `"np"`、`"jnp"` 或 `"torch"`。"""

    imports: str
    """生成模块需要的导入行。"""
    norm_function = "linalg.norm"
    """默认范数函数名，位于 `linalg` 子模块下。"""

    array_function = "array"
    """由 Python 序列构造数组的函数名。"""
    concatenate_function = "concatenate"
    """沿指定轴拼接数组的函数名。"""
    where_function = "where"
    """按条件逐元素选择的函数名。"""

    # 位于 linalg 子模块下、与 NumPy 不兼容的名称。
    _LINALG_PREFIX: frozenset[str] = frozenset({"norm", "det", "inv", "solve"})
    _NAME_MAP: dict[str, str] = {
        "if_else": "where",
        "greater_than": "greater",
        "less_than": "less",
        "logic_and": "logical_and",
        "logic_or": "logical_or",
        "logic_not": "logical_not",
        "max_reduce": "max",
        "min_reduce": "min",
        "unsqueeze": "expand_dims",
    }

    # Torch 覆盖了一部分 NumPy 名字，另外用 `amax`/`amin` 表示按轴归约，
    # 因为 `torch.max(x, dim=...)` 返回 (values, indices) 而非裸张量。
    _TORCH_NAME_MAP: dict[str, str] = {
        "if_else": "where",
        "greater_than": "greater",
        "less_than": "less",
        "logic_and": "logical_and",
        "logic_or": "logical_or",
        "logic_not": "logical_not",
        "max_reduce": "amax",
        "min_reduce": "amin",
        "expand_dims": "unsqueeze",
        "unsqueeze": "unsqueeze",
        "degrees": "rad2deg",
        "radians": "deg2rad",
        "concatenate": "cat",
        "power": "pow",
    }

    # Torch 归约与拼接轴参数叫 `dim`，广播式归约叫 `dim`/`keepdim`。
    _TORCH_KWARG_MAP: dict[str, str] = {"axis": "dim", "keepdims": "keepdim"}

    # 语法就是 Python 运算符的运算符重载。
    _BUILTIN_OPS: dict[str, str] = {
        "add": "({} + {})",
        "sub": "({} - {})",
        "mul": "({} * {})",
        "truediv": "({} / {})",
        "neg": "(-{})",
    }

    def __init__(
        self,
        alias: str,
        *,
        device: str = "cpu",
        dtype: str = "float32",
    ) -> None:
        """按后端别名配置该降低器。

        Args:
            alias: 后端别名，`"jnp"` 选择 JAX、`"torch"` 选择 PyTorch，
                其余取值选择 NumPy。
            device: Torch 目标设备字符串，非 Torch 方言忽略。
            dtype: Torch 目标精度 `"float32"` 或 `"float64"`，非 Torch 方言忽略。
        """
        self.literal_keys: frozenset[str] = frozenset()
        self.matrix_shapes: dict[str, tuple[int, int]] = {}
        self.sparse_shapes: dict[str, tuple[int, int]] = {}
        self.matrix_views: dict[str, MatrixView | None] = {}
        self._alias = alias
        self.alias = alias
        self._device = device
        self._dtype = dtype
        if alias == "jnp":
            self.imports = "import jax\nimport jax.numpy as jnp"
        elif alias == "torch":
            self.imports = "import torch"
        else:
            self.imports = "import numpy as np"

    def _asarray(self, expression: str) -> str:
        """把宿主值或张量表达式规约成后端原生数组。

        对 Torch 使用生成模块里的 `_torch_tensor`，它透传已有张量（保留梯度），
        只对宿主值做 device/dtype 转换。

        Args:
            expression: 待规约的源码表达式。

        Returns:
            规约后的源码表达式。
        """
        if self._alias == "torch":
            return f"_torch_tensor({expression})"
        return f"{self._alias}.asarray({expression})"

    def _torch_constants(self) -> str:
        """返回 Torch 张量构造器使用的 device/dtype 关键字参数。"""
        return "dtype=_TORCH_DTYPE, device=_TORCH_DEVICE"

    def empty_array(self) -> str:
        """降低一个静态空向量。"""
        if self._alias == "torch":
            return "_torch_tensor([])"
        return f"{self._alias}.array([])"

    def literal(self, value: object) -> str:
        """把 Python 字面量降为后端源码，编译期不导入后端。

        Args:
            value: 布尔、整数、字符串、浮点、数组或其它 `array` 接受的值。

        Returns:
            构造该字面量的源码片段。
        """
        if PAYLOADS.is_ref(value):
            key = cast(PayloadRef, value)["asset_key"]
            if key in self.literal_keys:
                return f"_LITERAL_ASSETS[{key!r}]"
        if PAYLOADS.is_external(value):
            return self.parameter_value(value)
        if PAYLOADS.is_ref(value):
            value = PAYLOADS.resolve(value)
        if isinstance(value, bool | int | str):
            return repr(value)
        if isinstance(value, float):
            if self._alias == "jnp":
                return f"jnp.asarray({value!r}, dtype=float)"
            if self._alias == "torch":
                return f"_torch_tensor({value!r})"
            return f"np.float64({value!r})"
        if isinstance(value, np.ndarray):
            value = value.tolist()
        if self._alias == "torch":
            return f"_torch_tensor({value!r})"
        return f"{self._alias}.array({value!r})"

    def parameter_value(self, value: object) -> str:
        """降低内联参数或外部 payload 引用。

        Args:
            value: 内联参数值，或指向外部数组的 payload 引用。

        Returns:
            字面量源码，或读取外部数组的加载表达式。
        """
        if PAYLOADS.is_external(value):
            key = cast(PayloadRef, value)["asset_key"]
            return self._asarray(f"_load_payload_array({key!r})")
        return self.literal(value)

    def resource_array(
        self,
        value: object,
        *,
        reshape: str | None = None,
        inline_value: object | None = None,
    ) -> str:
        """为 NumPy/JAX 插值模板降低数值资源数据。

        Args:
            value: 资源数组值，或指向外部数组的 payload 引用。
            reshape: 外部数组读取后应用的形状源码，默认 `None` 表示不重塑。
            inline_value: 内联资源值，默认 `None` 表示从 `value` 解析。

        Returns:
            资源数组的源码表达式。
        """
        if PAYLOADS.is_external(value):
            key = cast(PayloadRef, value)["asset_key"]
            expression = self._asarray(f"_load_payload_array({key!r})")
            return f"{expression}.reshape({reshape})" if reshape else expression
        literal = (
            inline_value
            if inline_value is not None
            else np.asarray(PAYLOADS.resolve(value), dtype=float).tolist()
        )
        expression = (
            f"_torch_tensor({literal!r})"
            if self._alias == "torch"
            else f"{self._alias}.array({literal!r})"
        )
        return f"{expression}.reshape({reshape})" if reshape else expression

    def array_from_scalars(self, items: list[str]) -> str:
        """把标量源码表达式拼成一维后端数组。

        Args:
            items: 各分量的源码表达式。

        Returns:
            构造一维数组的源码片段。
        """
        if self._alias == "torch":
            return f"_torch_stack([{', '.join(items)}])"
        return f"{self._alias}.array([{', '.join(items)}])"

    def zeros(self, shape: str) -> str:
        """创建零数组，其形状已由 plan 校验。

        Args:
            shape: 形状源码。

        Returns:
            零数组的源码片段。
        """
        if self._alias == "torch":
            return f"torch.zeros({shape}, {self._torch_constants()})"
        return f"{self._alias}.zeros({shape})"

    def flatten_storage(self, expression: str) -> str:
        """把值转成 FlyRuler 的扁平行主序存储 ABI。

        Args:
            expression: 待展平的源码表达式。

        Returns:
            展平后的源码片段。
        """
        return f"{self._asarray(expression)}.reshape(-1)"

    def flatten_output(self, expression: str, _size: int, _shape: list[int]) -> str:
        """把单个路由输出打包进公开的扁平行主序向量。

        Args:
            expression: 待打包的输出表达式。
            _size: 该方言不使用的元素个数。
            _shape: 该方言不使用的逻辑形状。

        Returns:
            展平后的输出源码片段。
        """
        return self.flatten_storage(expression)

    def reshape_storage(self, expression: str, shape: str) -> str:
        """把扁平行主序值还原成声明的存储形状。

        Args:
            expression: 待重塑的源码表达式。
            shape: 目标形状源码。

        Returns:
            重塑后的源码片段。
        """
        if self._alias == "torch":
            return f"torch.reshape({self._asarray(expression)}, {shape})"
        return f"{self._alias}.reshape({expression}, {shape})"

    def concatenate(self, parts: str, axis: int = 0) -> str:
        """沿已知轴拼接结构性存储片段。

        Args:
            parts: 已写好的参数列表源码。
            axis: 拼接轴，默认 0。

        Returns:
            拼接调用的源码片段。
        """
        if self._alias == "torch":
            return f"torch.cat({parts}, dim={axis})"
        return f"{self._alias}.concatenate({parts}, axis={axis})"

    def lower_program(
        self,
        roots: Sequence[tuple[str, PyExprNode]],
        var_env: dict[str, str],
        *,
        program: ExpressionProgram | None = None,
    ) -> LoweredExpressionProgram:
        """把一个 Block phase 的全部根表达式降低为共享 SSA 程序。

        Args:
            roots: 目标名与根表达式节点的二元组序列。
            var_env: 变量路径到源码表达式的映射。

        Returns:
            含赋值序列与结果序列的降低后程序。
        """
        if program is None:
            program = build_expression_program(roots)
        assignments = tuple(
            LoweredAssignment(
                name=binding.name,
                operation=binding.operation,
                shape=binding.shape,
                code=self.lower_expr(
                    binding.node,
                    var_env,
                    program.references,
                    expand_expr_id=binding.node.expr_id,
                ),
            )
            for binding in program.bindings
        )
        results: list[LoweredResult] = []
        for result in program.results:
            code = (
                result.reference
                if result.reference is not None
                else self.lower_expr(result.node, var_env, program.references)
            )
            view = matrix_view(result.node, self.sparse_shapes, self.matrix_views)
            if view is not None:
                code = f"_MATRICES[{view.path!r}].dense({code}, {view.transposed!r})"
            results.append(LoweredResult(result.target, code))
        return LoweredExpressionProgram(assignments=assignments, results=tuple(results))

    def lower_expr(
        self,
        node: PyExprNode,
        var_env: dict[str, str],
        references: Mapping[str, str] | None = None,
        *,
        expand_expr_id: str | None = None,
    ) -> str:
        """递归降低单个类型化 IR 节点。

        节点类型分发在 CasADi lowerer 里刻意重复了一份：把它留在本地可以避免引入
        控制流被拆到三个文件的虚基类，同时每个分支依然短小直接。

        Args:
            node: 待降低的表达式节点。
            var_env: 变量路径到源码表达式的映射。
            references: 已降低公共子表达式的缓存，默认 `None` 表示不使用。
            expand_expr_id: 需要强制展开而不是引用缓存的表达式 id，默认 `None`。

        Returns:
            该节点的后端源码表达式。

        Raises:
            KeyError: 信号节点在 `var_env` 中找不到映射。
            ValueError: 整数索引缺值、节点类型未知、表达式缺少算子、
                `resource_call` 没有资源声明，或形状不是静态整数。
        """
        if (
            references is not None
            and node.expr_id is not None
            and node.expr_id != expand_expr_id
            and node.expr_id in references
        ):
            return references[node.expr_id]

        def lower(child: PyExprNode) -> str:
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
                self.empty_array() if node.value is None else self.literal(node.value)
            )
        if node.kind == "list":
            return "[" + ", ".join(lower(item) for item in (node.items or [])) + "]"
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
            return "0.0"

        # NumPy 与 JAX 拒绝以零秩值做矩阵乘法。FlyRuler 有意把声明为
        # 单元素的向量存成 Scalar，因此只对 matmul 恢复其向量秩。
        # 这与 Rust 的元数据规则一致，
        # 且不影响普通的标量乘法。
        if op == "matmul":
            node_args = node.args or []
            view = matrix_view(node_args[0], self.sparse_shapes, self.matrix_views)
            if view is not None:
                return (
                    f"_MATRICES[{view.path!r}].multiply("
                    f"{lower(node_args[0])}, {lower(node_args[1])}, "
                    f"{view.transposed!r})"
                )
            args_lowered = [lower(a) for a in node_args]
            lhs = (
                f"{self._asarray(args_lowered[0])}.reshape(-1)"
                if (node_args[0].dim or node_args[0].shape) == [1]
                else args_lowered[0]
            )
            rhs = (
                f"{self._asarray(args_lowered[1])}.reshape(-1)"
                if (node_args[1].dim or node_args[1].shape) == [1]
                else args_lowered[1]
            )
            return f"({lhs} @ {rhs})"

        # --- 具有特殊语法的内建运算 ---
        if op in self._BUILTIN_OPS:
            args_lowered = [lower(a) for a in (node.args or [])]
            tmpl = self._BUILTIN_OPS[op]
            return tmpl.format(*args_lowered)

        # --- pow（幂）---
        if op == "pow":
            args_lowered = [lower(a) for a in (node.args or [])]
            if self._alias == "torch":
                return f"torch.pow({args_lowered[0]}, {args_lowered[1]})"
            return f"{self._alias}.power({args_lowered[0]}, {args_lowered[1]})"

        # --- getitem（索引）---
        if op == "getitem":
            node_args = node.args or []
            args_lowered = [lower(a) for a in node_args]
            if node_args and (node_args[0].dim or node_args[0].shape) == [1]:
                return args_lowered[0]
            return f"{args_lowered[0]}[{args_lowered[1]}]"

        # 形状参数属于编译后的程序，而不是运行时值。
        # 把它们 lower 成 Python 整数/元组，
        # JAX 在追踪 `jit`/`vmap` 时才能看到具体维度。
        # 若把字面量交给 `literal()`，会生成 `jnp.array([rows, cols])`；
        # 在追踪中的函数里该数组会变成 JitTracer，
        # JAX 会正确地将其拒绝为动态形状。
        if op in ("zeros", "ones"):
            shape_node = (node.args or [])[0]
            shape_value = shape_node.value
            if isinstance(shape_value, int):
                static_shape = repr(shape_value)
            elif isinstance(shape_value, list | tuple):
                static_shape = repr(tuple(int(size) for size in shape_value))
            else:
                raise ValueError(f"{op} requires a static integer shape")
            if self._alias == "torch":
                return f"torch.{op}({static_shape}, {self._torch_constants()})"
            return f"{self._alias}.{op}({static_shape})"

        if op == "reshape":
            reshape_args = node.args or []
            if len(reshape_args) != 2:
                raise ValueError("reshape requires a value and a static shape")
            shape_value = reshape_args[1].value
            if isinstance(shape_value, int):
                static_shape = repr((shape_value,))
            elif isinstance(shape_value, list | tuple):
                static_shape = repr(tuple(int(size) for size in shape_value))
            else:
                raise ValueError("reshape requires a static integer shape")
            if self._alias == "torch":
                return (
                    f"torch.reshape("
                    f"{self._asarray(lower(reshape_args[0]))}, "
                    f"{static_shape})"
                )
            return f"{self._alias}.reshape({lower(reshape_args[0])}, {static_shape})"

        # Hadamard 是代数运算，而不是 NumPy/JAX 的函数名。
        # 生成 `a * b` 可在两种后端上都保持逐元素语义。
        if op == "hadamard":
            args_lowered = [lower(a) for a in (node.args or [])]
            return f"(({args_lowered[0]}) * ({args_lowered[1]}))"

        # --- transpose（转置）---
        if (
            op == "transpose"
            and matrix_view(node, self.sparse_shapes, self.matrix_views) is not None
        ):
            return lower((node.args or [])[0])
        if op == "transpose":
            args_lowered = [lower(a) for a in (node.args or [])]
            return f"{args_lowered[0]}.T"

        if op == "call":
            from ...ops import _call_key

            if node.call_json is None:
                raise ValueError("User call is missing its specification")
            specification = cast(dict[str, object], json.loads(node.call_json))
            key = _call_key(specification)
            lowered = [
                self.lower_expr(arg, var_env, references) for arg in node.args or []
            ]
            if self._alias == "torch":
                lowered = [self._asarray(argument) for argument in lowered]
            arguments = ", ".join(lowered)
            return f"_CALLS[{key!r}]({arguments})"

        # --- resource_call（资源调用）---
        if op == "resource_call":
            resource_node = (node.kwargs or {}).get("resource")
            if resource_node is None or resource_node.kind != "resource":
                raise ValueError(
                    "resource_call requires a resource declaration in kwargs."
                )
            arguments = ", ".join(lower(argument) for argument in (node.args or []))
            code = f"_RESOURCES[{(resource_node.path or '')!r}]([{arguments}])"
            path = resource_node.path or ""
            if path in self.matrix_shapes and path not in self.sparse_shapes:
                return f"{code}.reshape({self.matrix_shapes[path]!r})"
            return code

        if op == "concatenate":
            first = (node.args or [])[0]
            if first is not None and first.kind == "list":
                values: list[str] = []
                for expression_item in first.items or []:
                    value = lower(expression_item)
                    shape = expression_item.dim or expression_item.shape or []
                    values.append(
                        f"{self._asarray(value)}.reshape(-1)" if shape == [1] else value
                    )
                axis_node = (node.kwargs or {}).get("axis")
                axis = axis_node.value if axis_node is not None else 0
                if self._alias == "torch":
                    return f"torch.cat([{', '.join(values)}], dim={axis})"
                return f"{self._alias}.concatenate([{', '.join(values)}], axis={axis})"

        # --- vector / matrix / scalar / flatten（向量/矩阵/标量/展平）---
        if op in ("vector", "matrix", "scalar", "flatten"):
            args_lowered = [lower(a) for a in (node.args or [])]
            if not args_lowered:
                return self.empty_array()
            if op == "vector":
                first = (node.args or [])[0]
                if first is not None and first.kind == "list":
                    # 即使运行时值以形状 (1,) 传入，
                    # FlyRuler 的 Scalar 存储也只有一个元素。
                    # 对每个分量做归一化，可避免 NumPy 2 拒绝
                    # `[scalar, array([x]), scalar]` 这种异构构造，
                    # 并让 JAX 得到相同的静态一维结果。
                    components: list[str] = []
                    for component_node in first.items or []:
                        value = lower(component_node)
                        components.append(f"{self._asarray(value)}.reshape(-1)[0]")
                    if self._alias == "np":
                        # 归一化后每个分量都是标量，
                        # asarray 可直接构造所需的向量。
                        return f"np.asarray([{', '.join(components)}])"
                    if self._alias == "torch":
                        return f"_torch_stack([{', '.join(components)}])"
                    return f"jnp.stack([{', '.join(components)}], axis=0)"
                return f"{self._asarray(args_lowered[0])}.flatten()"
            if op == "matrix":
                first = (node.args or [])[0]
                if first is not None and first.kind == "list":
                    rows: list[str] = []
                    for row in first.items or []:
                        if row.kind == "list":
                            cells: list[str] = []
                            for matrix_cell in row.items or []:
                                value = lower(matrix_cell)
                                scalar_value = f"{self._asarray(value)}.reshape(-1)[0]"
                                cells.append(scalar_value)
                            if self._alias == "np":
                                rows.append(f"np.asarray([{', '.join(cells)}])")
                            elif self._alias == "torch":
                                rows.append(f"_torch_stack([{', '.join(cells)}])")
                            else:
                                rows.append(f"jnp.stack([{', '.join(cells)}], axis=0)")
                        else:
                            # 即使同一矩阵中仍有一行动态列表，authoring 也会
                            # 把全字面量的行折叠成一个字面量节点。
                            # 需要单独归一化该行，否则通用的嵌套 asarray
                            # 会同时收到标量与形状 (1,) 的数组，
                            # 两种形式混在一起。
                            rows.append(f"{self._asarray(lower(row))}.reshape(-1)")
                    if not rows:
                        return self._asarray(args_lowered[0])
                    if self._alias == "torch":
                        return f"torch.stack([{', '.join(rows)}], dim=0)"
                    return f"{self._alias}.stack([{', '.join(rows)}], axis=0)"
                return self._asarray(args_lowered[0])
            if op == "scalar":
                return args_lowered[0]
            if op == "flatten":
                return f"{self._asarray(args_lowered[0])}.flatten()"

        if op == "stop_gradient":
            args_lowered = [lower(a) for a in (node.args or [])]
            if self._alias == "jnp":
                return f"jax.lax.stop_gradient({args_lowered[0]})"
            if self._alias == "torch":
                return f"({args_lowered[0]}).detach()"
            return args_lowered[0]

        # --- ste：直通估计器 ---
        if op == "ste":
            args_lowered = [lower(a) for a in (node.args or [])]
            if self._alias == "jnp":
                forward, backward = args_lowered
                stopped = f"jax.lax.stop_gradient(({forward}) - ({backward}))"
                return f"(({backward}) + {stopped})"
            if self._alias == "torch":
                forward, backward = args_lowered
                return f"(({backward}) + (({forward}) - ({backward})).detach())"
            return args_lowered[0]

        if op == "get_at":
            args_lowered = [lower(a) for a in (node.args or [])]
            return f"({args_lowered[0]})[{args_lowered[1]}]"

        if op in ("update_at", "add_at") and self._alias == "jnp":
            args_lowered = [lower(a) for a in (node.args or [])]
            method = "set" if op == "update_at" else "add"
            return (
                f"({args_lowered[0]}).at[{args_lowered[1]}].{method}({args_lowered[2]})"
            )
        if op in ("update_at", "add_at"):
            args_lowered = [lower(a) for a in (node.args or [])]
            return f"_{op}({', '.join(args_lowered)})"

        if op in {
            "smooth_abs",
            "smooth_norm",
            "smooth_positive",
            "smooth_clip",
            "regularized_divide",
            "smooth_sqrt",
        }:
            args = [lower(a) for a in (node.args or [])]
            if op == "smooth_abs":
                return f"{self._alias}.sqrt(({args[0]}) ** 2 + ({args[1]}) ** 2)"
            if op == "smooth_norm":
                return (
                    f"{self._alias}.sqrt({self._alias}.sum(({args[0]}) ** 2)"
                    f" + ({args[1]}) ** 2)"
                )
            if op == "smooth_positive":
                smooth_abs = f"{self._alias}.sqrt(({args[0]}) ** 2 + ({args[1]}) ** 2)"
                return f"(0.5 * (({args[0]}) + {smooth_abs}))"
            if op == "smooth_clip":
                low_delta = f"(({args[0]}) - ({args[1]}))"
                high_delta = f"(({args[0]}) - ({args[2]}))"
                low_positive = (
                    f"0.5 * ({low_delta} + {self._alias}.sqrt({low_delta} ** 2"
                    f" + ({args[3]}) ** 2))"
                )
                high_positive = (
                    f"0.5 * ({high_delta} + {self._alias}.sqrt({high_delta} ** 2"
                    f" + ({args[3]}) ** 2))"
                )
                return f"(({args[1]}) + {low_positive} - {high_positive})"
            if op == "regularized_divide":
                return (
                    f"((({args[0]}) * ({args[1]})) / "
                    f"(({args[1]}) ** 2 + ({args[2]}) ** 2))"
                )
            positive = (
                f"0.5 * (({args[0]}) + {self._alias}.sqrt(({args[0]}) ** 2"
                f" + ({args[1]}) ** 2))"
            )
            return f"{self._alias}.sqrt({positive})"

        # --- 其余运算：分派到 np./jnp./torch.<backend_name>(...) ---
        spec = get_op_spec(op)
        target = spec.backend_name or spec.name
        if self._alias == "torch":
            target = self._TORCH_NAME_MAP.get(target, target)
        else:
            target = self._NAME_MAP.get(target, target)
        if target in self._LINALG_PREFIX:
            target = f"linalg.{target}"

        # Torch 没有 `polyval`，用生成模块里的 Horner 辅助函数保持 NumPy 语义。
        if op == "polyval" and self._alias == "torch":
            coefficients, argument = (lower(argument) for argument in (node.args or []))
            return f"_torch_polyval({coefficients}, {argument})"

        args_lowered = [lower(a) for a in (node.args or [])]
        kwargs = node.kwargs or {}

        kwargs_lowered: dict[str, str] = {}
        for k, v in kwargs.items():
            key = self._TORCH_KWARG_MAP.get(k, k) if self._alias == "torch" else k
            if k == "axis" and v.kind == "literal":
                val = v.value
                if val is None or (isinstance(val, list) and len(val) == 0):
                    pass
                elif isinstance(val, int | float):
                    kwargs_lowered[key] = str(int(val))
                else:
                    kwargs_lowered[key] = lower(v)
            else:
                kwargs_lowered[key] = lower(v)

        if self._alias == "torch" and op == "cross":
            # 显式给出 dim 可避免 torch.cross 的维度推断告警。
            return f"torch.cross({args_lowered[0]}, {args_lowered[1]}, dim=-1)"

        all_args = args_lowered + [f"{k}={v}" for k, v in kwargs_lowered.items()]
        if self._alias == "torch" and target == "eye":
            # eye 不继承输入张量的 dtype/device，必须显式对齐模块设置。
            all_args = [*all_args, f"{self._torch_constants()}"]
        return f"{self._alias}.{target}({', '.join(all_args)})"
