"""Expression lowering for the closely aligned NumPy and JAX dialects.

NumPy and JAX share the vast majority of their lowering logic.  This module
keeps their small semantic differences as explicit alias checks. There is no
backend subclass protocol: the complete source spelling of an operation can be
read in this one file.

CasADi lowering is intentionally **not** included here because its API differs
significantly (``ca.mtimes`` instead of ``@``, ``ca.vertcat`` instead of
``concatenate``, ``ca.DM``/``ca.SX`` literals, etc.).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from typing import cast

import numpy as np

from ..._core import PyExprNode, get_op_spec
from ...payloads import PAYLOADS, PayloadRef
from .expression_program import (
    LoweredAssignment,
    LoweredExpressionProgram,
    LoweredResult,
    build_expression_program,
)


class NumPyLikeExpressionLowerer:
    """Lower typed expression nodes to NumPy or JAX source code."""

    alias: str
    imports: str
    norm_function = "linalg.norm"
    array_function = "array"
    concatenate_function = "concatenate"
    where_function = "where"

    # NumPy-incompatible names that live under the linalg submodule.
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

    # Operator overloads whose syntax is just Python operators.
    _BUILTIN_OPS: dict[str, str] = {
        "add": "({} + {})",
        "sub": "({} - {})",
        "mul": "({} * {})",
        "truediv": "({} / {})",
        "neg": "(-{})",
    }

    def __init__(self, alias: str) -> None:
        self._alias = alias
        self.alias = alias
        self.imports = (
            "import jax\nimport jax.numpy as jnp"
            if alias == "jnp"
            else "import numpy as np"
        )

    def literal(self, value: object) -> str:
        """Lower a Python literal without importing the backend during compile."""
        if isinstance(value, bool | int | str):
            return repr(value)
        if isinstance(value, float):
            return f"{self._alias}.float64({value!r})"
        if isinstance(value, np.ndarray):
            value = value.tolist()
        return f"{self._alias}.array({value!r})"

    def parameter_value(self, value: object) -> str:
        """Lower an inline parameter or an external payload reference."""
        if PAYLOADS.is_ref(value):
            key = cast(PayloadRef, value)["asset_key"]
            return f"{self._alias}.asarray(_load_payload_array({key!r}))"
        return self.literal(value)

    def resource_array(
        self,
        value: object,
        *,
        reshape: str | None = None,
        inline_value: object | None = None,
    ) -> str:
        """Lower numeric resource data for the NumPy/JAX interpolator template."""
        if PAYLOADS.is_ref(value):
            key = cast(PayloadRef, value)["asset_key"]
            expression = f"{self._alias}.asarray(_load_payload_array({key!r}))"
            return f"{expression}.reshape({reshape})" if reshape else expression
        literal = (
            inline_value
            if inline_value is not None
            else np.asarray(PAYLOADS.resolve(value), dtype=float).tolist()
        )
        return f"{self._alias}.array({literal!r})"

    def array_from_scalars(self, items: list[str]) -> str:
        """Build a one-dimensional backend array from scalar source expressions."""
        return f"{self._alias}.array([{', '.join(items)}])"

    def zeros(self, shape: str) -> str:
        """Create a zero array whose shape is already validated by the plan."""
        return f"{self._alias}.zeros({shape})"

    def flatten_storage(self, expression: str) -> str:
        """Convert a value to FlyRuler's flat row-major storage ABI."""
        return f"{self._alias}.asarray({expression}).reshape(-1)"

    def flatten_output(self, expression: str, _size: int, _shape: list[int]) -> str:
        """Pack one routed output into the public flat row-major vector."""
        return self.flatten_storage(expression)

    def reshape_storage(self, expression: str, shape: str) -> str:
        """Restore a flat row-major value to its declared storage shape."""
        return f"{self._alias}.reshape({expression}, {shape})"

    def concatenate(self, parts: str, axis: int = 0) -> str:
        """Join structural storage fragments along a known axis."""
        return f"{self._alias}.concatenate({parts}, axis={axis})"

    def lower_program(
        self,
        roots: Sequence[tuple[str, PyExprNode]],
        var_env: dict[str, str],
    ) -> LoweredExpressionProgram:
        """Lower all roots of one Block phase as a shared SSA program."""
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
        results = tuple(
            LoweredResult(
                target=result.target,
                code=(
                    result.reference
                    if result.reference is not None
                    else self.lower_expr(result.node, var_env, program.references)
                ),
            )
            for result in program.results
        )
        return LoweredExpressionProgram(assignments=assignments, results=results)

    def lower_expr(
        self,
        node: PyExprNode,
        var_env: dict[str, str],
        references: Mapping[str, str] | None = None,
        *,
        expand_expr_id: str | None = None,
    ) -> str:
        """Recursively lower one typed IR node.

        Node-kind dispatch is intentionally repeated in the CasADi lowerer.
        Keeping it local avoids a virtual base class whose control flow was
        split across three files, while each branch remains short and explicit.
        """
        if (
            references is not None
            and node.expr_id is not None
            and node.expr_id != expand_expr_id
            and node.expr_id in references
        ):
            return references[node.expr_id]

        def lower(child: PyExprNode, _var_env: dict[str, str] = var_env) -> str:
            # Existing operation branches pass var_env explicitly. Keeping the
            # local helper's second argument preserves those readable call
            # sites while every recursive descent shares the same SSA map.
            del _var_env
            return self.lower_expr(child, var_env, references)

        if node.kind == "signal":
            path = node.path or ""
            name = node.name or ""
            if path and path in var_env:
                return var_env[path]
            if name and name in var_env:
                return var_env[name]
            if node.expr is not None:
                return lower(node.expr, var_env)
            raise KeyError(f"No variable mapping for signal '{path or name}'")
        if node.kind == "literal":
            return (
                f"{self._alias}.array([])"
                if node.value is None
                else self.literal(node.value)
            )
        if node.kind == "list":
            return (
                "["
                + ", ".join(lower(item, var_env) for item in (node.items or []))
                + "]"
            )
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

        # --- const ---
        if op == "const":
            node_args = node.args
            if node_args:
                val = node_args[0].value
                if val is not None:
                    return self.literal(val)
            return "0.0"

        # NumPy and JAX reject matrix multiplication with a rank-zero value.
        # FlyRuler deliberately stores a declared one-element vector as Scalar,
        # so recover its vector rank only for matmul.  This mirrors the Rust
        # metadata rule and leaves ordinary scalar multiplication untouched.
        if op == "matmul":
            node_args = node.args or []
            args_lowered = [lower(a, var_env) for a in node_args]
            lhs = (
                f"{self._alias}.asarray({args_lowered[0]}).reshape(-1)"
                if (node_args[0].dim or node_args[0].shape) == [1]
                else args_lowered[0]
            )
            rhs = (
                f"{self._alias}.asarray({args_lowered[1]}).reshape(-1)"
                if (node_args[1].dim or node_args[1].shape) == [1]
                else args_lowered[1]
            )
            return f"({lhs} @ {rhs})"

        # --- Builtin ops with special syntax ---
        if op in self._BUILTIN_OPS:
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            tmpl = self._BUILTIN_OPS[op]
            return tmpl.format(*args_lowered)

        # --- pow ---
        if op == "pow":
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            return f"{self._alias}.power({args_lowered[0]}, {args_lowered[1]})"

        # --- getitem ---
        if op == "getitem":
            node_args = node.args or []
            args_lowered = [lower(a, var_env) for a in node_args]
            if node_args and (node_args[0].dim or node_args[0].shape) == [1]:
                return args_lowered[0]
            return f"{args_lowered[0]}[{args_lowered[1]}]"

        # Shape arguments belong to the compiled program, not to its runtime
        # values. Lower them as Python integers/tuples so JAX sees concrete
        # dimensions while tracing ``jit``/``vmap``. Sending the literal
        # through ``literal()`` would produce ``jnp.array([rows, cols])``;
        # inside a traced function that array becomes a JitTracer and JAX
        # correctly rejects it as a dynamic shape.
        if op in ("zeros", "ones"):
            shape_node = (node.args or [])[0]
            shape_value = shape_node.value
            if isinstance(shape_value, int):
                static_shape = repr(shape_value)
            elif isinstance(shape_value, list | tuple):
                static_shape = repr(tuple(int(size) for size in shape_value))
            else:
                raise ValueError(f"{op} requires a static integer shape")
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
            return (
                f"{self._alias}.reshape("
                f"{lower(reshape_args[0], var_env)}, {static_shape})"
            )

        # Hadamard is an algebraic operation, not a NumPy/JAX function name.
        # Emitting ``a * b`` preserves element-wise semantics on both backends.
        if op == "hadamard":
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            return f"(({args_lowered[0]}) * ({args_lowered[1]}))"

        # --- transpose ---
        if op == "transpose":
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            return f"{args_lowered[0]}.T"

        # --- resource_call ---
        if op == "resource_call":
            resource_node = (node.kwargs or {}).get("resource")
            if resource_node is None or resource_node.kind != "resource":
                raise ValueError(
                    "resource_call requires a resource declaration in kwargs."
                )
            arguments = ", ".join(
                lower(argument, var_env) for argument in (node.args or [])
            )
            return f"_RESOURCES[{(resource_node.path or '')!r}]([{arguments}])"

        if op == "concatenate":
            first = (node.args or [])[0]
            if first is not None and first.kind == "list":
                values: list[str] = []
                for expression_item in first.items or []:
                    value = lower(expression_item, var_env)
                    shape = expression_item.dim or expression_item.shape or []
                    values.append(
                        f"{self._alias}.asarray({value}).reshape(-1)"
                        if shape == [1]
                        else value
                    )
                axis_node = (node.kwargs or {}).get("axis")
                axis = axis_node.value if axis_node is not None else 0
                return f"{self._alias}.concatenate([{', '.join(values)}], axis={axis})"

        # --- vector / matrix / scalar / flatten ---
        if op in ("vector", "matrix", "scalar", "flatten"):
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            if not args_lowered:
                return f"{self._alias}.array([])"
            if op == "vector":
                first = (node.args or [])[0]
                if first is not None and first.kind == "list":
                    # FlyRuler Scalar storage is one element even when the
                    # runtime value arrived as shape (1,). Normalizing every
                    # component avoids NumPy 2's rejection of heterogeneous
                    # ``[scalar, array([x]), scalar]`` construction and gives
                    # JAX the same static one-dimensional result.
                    components: list[str] = []
                    for component_node in first.items or []:
                        value = lower(component_node, var_env)
                        # fr.math.scalar(literal) already lowers to a backend
                        # scalar, so wrapping it adds noise without protecting
                        # against shape-(1,) signal storage.
                        components.append(
                            value
                            if (
                                component_node.kind == "expr"
                                and component_node.op == "scalar"
                            )
                            or (
                                component_node.kind == "signal"
                                and component_node.expr is not None
                                and component_node.expr.op == "scalar"
                            )
                            else f"{self._alias}.asarray({value}).reshape(-1)[0]"
                        )
                    if self._alias == "np":
                        # NumPy 2.4's stack implementation mishandles a list
                        # containing only zero-dimensional arrays. Once each
                        # component is normalized, asarray is both simpler and
                        # has the exact vector semantics required here.
                        return f"np.asarray([{', '.join(components)}])"
                    return f"jnp.stack([{', '.join(components)}], axis=0)"
                return f"{self._alias}.asarray({args_lowered[0]}).flatten()"
            if op == "matrix":
                first = (node.args or [])[0]
                if first is not None and first.kind == "list":
                    rows: list[str] = []
                    for row in first.items or []:
                        if row.kind != "list":
                            break
                        cells: list[str] = []
                        for matrix_cell in row.items or []:
                            value = lower(matrix_cell, var_env)
                            cells.append(
                                value
                                if (
                                    matrix_cell.kind == "expr"
                                    and matrix_cell.op == "scalar"
                                )
                                or (
                                    matrix_cell.kind == "signal"
                                    and matrix_cell.expr is not None
                                    and matrix_cell.expr.op == "scalar"
                                )
                                else f"{self._alias}.asarray({value}).reshape(-1)[0]"
                            )
                        if self._alias == "np":
                            rows.append(f"[{', '.join(cells)}]")
                        else:
                            rows.append(f"jnp.stack([{', '.join(cells)}], axis=0)")
                    else:
                        if self._alias == "np":
                            return f"np.asarray([{', '.join(rows)}])"
                        return f"jnp.stack([{', '.join(rows)}], axis=0)"
                return f"{self._alias}.asarray({args_lowered[0]})"
            if op == "scalar":
                return args_lowered[0]
            if op == "flatten":
                return f"{self._alias}.asarray({args_lowered[0]}).flatten()"

        if op == "stop_gradient":
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            if self._alias == "jnp":
                return f"jax.lax.stop_gradient({args_lowered[0]})"
            return args_lowered[0]

        # --- ste: straight-through estimator ---
        if op == "ste":
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            if self._alias == "jnp":
                forward, backward = args_lowered
                stopped = f"jax.lax.stop_gradient(({forward}) - ({backward}))"
                return f"(({backward}) + {stopped})"
            return args_lowered[0]

        if op == "get_at":
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            return f"({args_lowered[0]})[{args_lowered[1]}]"

        if op in ("update_at", "add_at") and self._alias == "jnp":
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            method = "set" if op == "update_at" else "add"
            return (
                f"({args_lowered[0]}).at[{args_lowered[1]}].{method}({args_lowered[2]})"
            )
        if op in ("update_at", "add_at"):
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            return f"_{op}({', '.join(args_lowered)})"

        if op in {
            "smooth_abs",
            "smooth_norm",
            "smooth_positive",
            "smooth_clip",
            "regularized_divide",
            "smooth_sqrt",
        }:
            args = [lower(a, var_env) for a in (node.args or [])]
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

        # --- All other ops: dispatch to np./jnp.<backend_name>(...) ---
        spec = get_op_spec(op)
        target = spec.backend_name or spec.name
        target = self._NAME_MAP.get(target, target)
        if target in self._LINALG_PREFIX:
            target = f"linalg.{target}"

        args_lowered = [lower(a, var_env) for a in (node.args or [])]
        kwargs = node.kwargs or {}

        kwargs_lowered: dict[str, str] = {}
        for k, v in kwargs.items():
            if k == "axis" and v.kind == "literal":
                val = v.value
                if val is None or (isinstance(val, list) and len(val) == 0):
                    pass
                elif isinstance(val, int | float):
                    kwargs_lowered[k] = str(int(val))
                else:
                    kwargs_lowered[k] = lower(v, var_env)
            else:
                kwargs_lowered[k] = lower(v, var_env)

        all_args = args_lowered + [f"{k}={v}" for k, v in kwargs_lowered.items()]
        return f"{self._alias}.{target}({', '.join(all_args)})"
