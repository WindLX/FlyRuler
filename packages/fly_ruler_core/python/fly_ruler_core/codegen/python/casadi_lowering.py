"""Lower typed FlyRuler expressions into CasADi SX source expressions.

CasADi is intentionally separate from the NumPy/JAX lowerer. Its matrices are
column-major, concatenation uses ``vertcat``/``horzcat``, reductions have a
smaller API, and symbolic conditions cannot be evaluated as Python booleans.
Every branch in this file runs only after ``capabilities.py`` has accepted the
operation; unsupported operations therefore do not keep dead pseudo-lowerings
that suggest semantics FlyRuler cannot actually guarantee.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from math import prod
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


class CasADiExpressionLowerer:
    """Lower FlyRuler expression nodes to CasADi source expressions."""

    alias = "ca"
    imports = "import casadi as ca"
    norm_function = "norm_2"
    array_function = "vertcat"
    concatenate_function = "vertcat"
    where_function = "if_else"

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

    def literal(self, value: object) -> str:
        """Lower a Python literal to CasADi source without importing CasADi."""
        if isinstance(value, bool | int | str):
            return repr(value)
        if isinstance(value, float):
            return f"ca.SX({value!r})"
        if isinstance(value, np.ndarray):
            value = value.tolist()
        return f"ca.DM({value!r})"

    def parameter_value(self, value: object) -> str:
        """Lower an inline parameter or an external payload reference."""
        if PAYLOADS.is_ref(value):
            key = cast(PayloadRef, value)["asset_key"]
            return f"ca.DM(_load_payload_array({key!r}))"
        return self.literal(value)

    def resource_array(
        self,
        value: object,
        *,
        reshape: str | None = None,
        inline_value: object | None = None,
    ) -> str:
        """Lower numeric resource data for the CasADi interpolator template.

        CasADi interpolant constructors consume ordinary Python numeric lists,
        not symbolic ``DM`` values. External arrays therefore remain loader
        expressions while inline arrays are resolved and flattened here.
        """
        del inline_value
        if PAYLOADS.is_ref(value):
            key = cast(PayloadRef, value)["asset_key"]
            expression = f"_load_payload_array({key!r})"
            return f"{expression}.reshape({reshape})" if reshape else expression
        resolved = PAYLOADS.resolve(value)
        return repr(np.asarray(resolved, dtype=float).reshape(-1).tolist())

    def array_from_scalars(self, items: list[str]) -> str:
        """Build a CasADi column vector from scalar source expressions."""
        return f"ca.vertcat({', '.join(items)})"

    def zeros(self, shape: str) -> str:
        """Create a zero value using CasADi's explicit matrix dimensions."""
        dims = self._shape_dims(shape)
        if dims is None:
            return f"ca.DM.zeros({shape})"
        casadi_shape = f"{dims[0]}, 1" if len(dims) == 1 else ", ".join(dims)
        return f"ca.DM.zeros({casadi_shape})"

    def flatten_storage(self, expression: str) -> str:
        """Convert CasADi column-major matrices to FlyRuler row-major storage."""
        return f"ca.vec(({expression}).T)"

    def flatten_output(self, expression: str, size: int, shape: list[int]) -> str:
        """Pack one routed output into the public flat row-major vector.

        A CasADi scalar does not reliably expose ``.T`` whereas a matrix does.
        ``vertcat`` therefore normalizes scalar/vector outputs first; matrices
        are transposed before reshape so their external order stays row-major.
        """
        if len(shape) > 1:
            return f"ca.reshape(({expression}).T, {size}, 1)"
        return f"ca.reshape(ca.vertcat({expression}), {size}, 1)"

    def reshape_storage(self, expression: str, shape: str) -> str:
        """Restore FlyRuler row-major storage as a natural CasADi matrix."""
        dims = self._shape_dims(shape)
        if dims is None:
            return f"ca.reshape({expression}, {shape})"
        if len(dims) == 1:
            return f"ca.reshape({expression}, {dims[0]}, 1)"
        rows, cols = dims
        return f"ca.reshape({expression}, {cols}, {rows}).T"

    def concatenate(self, parts: str, axis: int = 0) -> str:
        """Join CasADi storage fragments with vertical or horizontal cat."""
        function = "vertcat" if axis == 0 else "horzcat"
        return f"ca.{function}(*{parts})"

    @staticmethod
    def _shape_dims(shape: str) -> list[str] | None:
        """Parse the concrete tuple shapes emitted by the typed Rust plan."""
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
        """Recursively lower one typed IR node to CasADi source.

        CasADi is deliberately independent from NumPy/JAX lowering because its
        matrix storage, concatenation, reduction, and symbolic control-flow
        semantics differ. Keeping node dispatch here makes those conversions
        visible without following inheritance hooks.
        """
        if (
            references is not None
            and node.expr_id is not None
            and node.expr_id != expand_expr_id
            and node.expr_id in references
        ):
            return references[node.expr_id]

        def lower(child: PyExprNode, _var_env: dict[str, str] = var_env) -> str:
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
                f"{self._alias}.DM([])"
                if node.value is None
                else self.literal(node.value)
            )
        if node.kind == "list":
            items = node.items or []
            if not items:
                return f"{self._alias}.DM([])"
            values = ", ".join(lower(item, var_env) for item in items)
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

        # --- const ---
        if op == "const":
            node_args = node.args
            if node_args:
                val = node_args[0].value
                if val is not None:
                    return self.literal(val)
            return f"{self._alias}.SX(0.0)"

        # -- Builtin ops with special syntax ---
        if op in self._BUILTIN_OPS:
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            tmpl = self._BUILTIN_OPS[op]
            if op == "matmul":
                return tmpl.format(self._alias, *args_lowered)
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

        if op == "get_at":
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            return f"({args_lowered[0]})[{args_lowered[1]}]"

        # --- transpose ---
        if op == "transpose":
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            return f"{args_lowered[0]}.T"

        # CasADi has no zeros_like/ones_like functions. Algebraic construction
        # preserves the exact symbolic shape and avoids inspecting SX values in
        # Python, which is essential for persistent symbolic graphs.
        if op in ("zeros_like", "ones_like"):
            value = lower((node.args or [])[0], var_env)
            return f"(0 * ({value}))" if op == "zeros_like" else f"(0 * ({value}) + 1)"

        # Shape-only creation must use concrete CasADi matrix constructors.
        # ``ca.zeros/ones/eye`` are not module functions, and routing these
        # operations through the generic registry-name fallback would only
        # fail when the generated module is first executed.
        if op in ("zeros", "ones", "eye"):
            shape = node.dim or node.shape or [1]
            rows = int(shape[0])
            cols = int(shape[1]) if len(shape) == 2 else 1
            if op == "eye":
                return f"ca.DM.eye({rows})"
            return f"ca.DM.{op}({rows}, {cols})"

        # --- reshape ---
        if op == "reshape":
            args = node.args or []
            args_lowered = [lower(a, var_env) for a in args]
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
            value = lower((node.args or [])[0], var_env)
            target_shape = node.dim or node.shape or [1]
            return self.reshape_storage(
                value, repr(tuple(int(size) for size in target_shape))
            )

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

        # --- vector / matrix / scalar / flatten / concatenate / stack ---
        if op in ("vector", "matrix", "scalar", "flatten", "concatenate", "stack"):
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            if not args_lowered:
                return f"{self._alias}.DM([])"
            if op == "vector":
                return f"{self._alias}.vec({self._alias}.vertcat({args_lowered[0]}))"
            if op == "matrix":
                first = (node.args or [])[0]
                if first is not None and first.kind == "literal":
                    literal_value = first.value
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
                return f"{self._alias}.SX({args_lowered[0]})"
            if op == "flatten":
                return self.flatten_storage(args_lowered[0])
            if op == "concatenate":
                first = (node.args or [])[0]
                if first is not None and first.kind == "list":
                    items = first.items or []
                    lowered = [lower(item, var_env) for item in items]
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
                    lowered = [lower(item, var_env) for item in items]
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
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            if len(args_lowered) == 3:
                x, lower_bound, upper = args_lowered
                return (
                    f"{self._alias}.fmax("
                    f"{self._alias}.fmin({x}, {upper}), {lower_bound})"
                )
            return f"{self._alias}.DM([])"

        if op == "norm":
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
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
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            return f"({args_lowered[0]} * ca.pi / 180.0)"
        if op == "degrees":
            args_lowered = [lower(a, var_env) for a in (node.args or [])]
            return f"({args_lowered[0]} * 180.0 / ca.pi)"

        if op in {
            "smooth_abs",
            "smooth_norm",
            "smooth_positive",
            "smooth_clip",
            "regularized_divide",
            "smooth_sqrt",
        }:
            regularized_args = [
                lower(argument, var_env) for argument in (node.args or [])
            ]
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

        args_lowered = [lower(a, var_env) for a in (node.args or [])]
        kwargs_lowered = {k: lower(v, var_env) for k, v in (node.kwargs or {}).items()}

        all_args = args_lowered + [f"{k}={v}" for k, v in kwargs_lowered.items()]
        return f"{self._alias}.{target}({', '.join(all_args)})"

    def _lower_reduction(
        self,
        op: str,
        node: PyExprNode,
        var_env: dict[str, str],
        references: Mapping[str, str] | None,
    ) -> str:
        def lower(child: PyExprNode, _var_env: dict[str, str] = var_env) -> str:
            del _var_env
            return self.lower_expr(child, var_env, references)

        args_lowered = [lower(a, var_env) for a in (node.args or [])]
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
            # CasADi has no product reduction. The input shape is fixed in the
            # compiled plan, so emit the exact finite multiplication instead of
            # the old exp(sum(log(x))) approximation, which changed signs,
            # mishandled zeros and corrupted derivatives.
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
