"""CasADi expression lowering for generated Python code."""

from __future__ import annotations

from typing import Protocol, cast

from .._core import PyExprNode, get_op_spec
from .expr_common import ExpressionLoweringCommon


class _CasADiShapeHooks(Protocol):
    def _reshape(self, expr: str, shape: str) -> str: ...

    def _flatten(self, expr: str) -> str: ...


class CasADiExpressionLowerer(ExpressionLoweringCommon):
    """Lower FlyRuler expression nodes to CasADi source expressions."""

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

    def _empty_array_expr(self) -> str:
        return f"{self._alias}.DM([])"

    def _shape_hooks(self) -> _CasADiShapeHooks:
        return cast(_CasADiShapeHooks, self)

    def _lower_expr(self, node: PyExprNode, var_env: dict[str, str]) -> str:
        op = node.op
        if op is None:
            raise ValueError("Expr node has no op")

        if op == "const":
            node_args = node.args
            if node_args:
                val = node_args[0].value
                if val is not None:
                    return self._literal_py(val)
            return f"{self._alias}.SX(0.0)"

        if op in self._BUILTIN_OPS:
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            tmpl = self._BUILTIN_OPS[op]
            if op == "matmul":
                return tmpl.format(self._alias, *args_lowered)
            return tmpl.format(*args_lowered)

        if op == "pow":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return f"{self._alias}.power({args_lowered[0]}, {args_lowered[1]})"

        if op == "getitem":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            if len(args_lowered) >= 2:
                index_node = (node.args or [])[1]
                if index_node is not None and index_node.kind == "literal":
                    val = index_node.value
                    slice_str = self._slice_literal(val)
                    if slice_str is not None:
                        return f"{args_lowered[0]}[{slice_str}]"
                    if isinstance(val, int):
                        return f"{args_lowered[0]}[{val}]"
            return f"{args_lowered[0]}[{args_lowered[1]}]"

        if op == "transpose":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return f"{args_lowered[0]}.T"

        if op == "reshape":
            args = node.args or []
            args_lowered = [self.lower_expr(a, var_env) for a in args]
            if len(args_lowered) >= 2:
                shape_node = args[1]
                if shape_node is not None:
                    shape_value = shape_node.value
                    if isinstance(shape_value, list):
                        return self._shape_hooks()._reshape(
                            args_lowered[0],
                            repr(tuple(int(v) for v in shape_value)),
                        )
                    if isinstance(shape_value, tuple):
                        return self._shape_hooks()._reshape(
                            args_lowered[0], repr(shape_value)
                        )
                return self._shape_hooks()._reshape(args_lowered[0], args_lowered[1])

        if op == "resource_call":
            return self._lower_resource_call(node, var_env)

        if op in ("vector", "matrix", "scalar", "flatten", "concatenate"):
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            if not args_lowered:
                return f"{self._alias}.DM([])"
            if op == "vector":
                return f"{self._alias}.vec({self._alias}.vertcat({args_lowered[0]}))"
            if op == "matrix":
                first = (node.args or [])[0]
                if first is not None and first.kind == "literal":
                    value = first.value
                    if (
                        isinstance(value, list)
                        and value
                        and all(isinstance(row, list) for row in value)
                    ):
                        return args_lowered[0]
                if first is not None and first.kind == "list":
                    items = first.items or []
                    n_rows = len(items)
                    if n_rows > 0:
                        return self._shape_hooks()._reshape(
                            f"{self._alias}.vertcat({args_lowered[0]})",
                            f"({n_rows}, -1)",
                        )
                return self._shape_hooks()._reshape(
                    f"{self._alias}.vertcat({args_lowered[0]})", "(-1, 1)"
                )
            if op == "scalar":
                return f"{self._alias}.SX({args_lowered[0]})"
            if op == "flatten":
                return self._shape_hooks()._flatten(args_lowered[0])
            if op == "concatenate":
                first = (node.args or [])[0]
                if first is not None and first.kind == "list":
                    items = first.items or []
                    lowered = [self.lower_expr(item, var_env) for item in items]
                    if lowered:
                        return f"{self._alias}.vertcat({', '.join(lowered)})"
                    return f"{self._alias}.DM([])"
                return f"{self._alias}.vertcat({args_lowered[0]})"

        if op == "clip":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            if len(args_lowered) == 3:
                x, lower, upper = args_lowered
                return f"{self._alias}.fmax({self._alias}.fmin({x}, {upper}), {lower})"
            return f"{self._alias}.DM([])"

        if op == "norm":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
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
            return self._lower_reduction(op, node, var_env)

        if op == "radians":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return f"({args_lowered[0]} * ca.pi / 180.0)"
        if op == "degrees":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return f"({args_lowered[0]} * 180.0 / ca.pi)"

        if op == "round":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return f"(ca.floor({args_lowered[0]} + 0.5))"

        if op == "stop_gradient":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return args_lowered[0]

        if op == "ste":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return args_lowered[0]

        if op in {
            "smooth_abs",
            "smooth_norm",
            "smooth_positive",
            "smooth_clip",
            "regularized_divide",
            "smooth_sqrt",
        }:
            values = [self.lower_expr(a, var_env) for a in (node.args or [])]
            if op == "smooth_abs":
                return f"ca.sqrt(({values[0]}) ** 2 + ({values[1]}) ** 2)"
            if op == "smooth_norm":
                return f"ca.sqrt(ca.sumsqr({values[0]}) + ({values[1]}) ** 2)"
            if op == "smooth_positive":
                smooth_abs = f"ca.sqrt(({values[0]}) ** 2 + ({values[1]}) ** 2)"
                return f"(0.5 * (({values[0]}) + {smooth_abs}))"
            if op == "smooth_clip":
                low_delta = f"(({values[0]}) - ({values[1]}))"
                high_delta = f"(({values[0]}) - ({values[2]}))"
                low_positive = (
                    f"0.5 * ({low_delta} + ca.sqrt({low_delta} ** 2"
                    f" + ({values[3]}) ** 2))"
                )
                high_positive = (
                    f"0.5 * ({high_delta} + ca.sqrt({high_delta} ** 2"
                    f" + ({values[3]}) ** 2))"
                )
                return f"(({values[1]}) + {low_positive} - {high_positive})"
            if op == "regularized_divide":
                return (
                    f"((({values[0]}) * ({values[1]})) / "
                    f"(({values[1]}) ** 2 + ({values[2]}) ** 2))"
                )
            positive = (
                f"0.5 * (({values[0]}) + ca.sqrt("
                f"({values[0]}) ** 2 + ({values[1]}) ** 2))"
            )
            return f"ca.sqrt({positive})"

        spec = get_op_spec(op)
        target = spec.backend_name or spec.name
        target = self._CASADI_NAME_MAP.get(target, target)

        args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
        kwargs_lowered = {
            k: self.lower_expr(v, var_env) for k, v in (node.kwargs or {}).items()
        }

        all_args = args_lowered + [f"{k}={v}" for k, v in kwargs_lowered.items()]
        return f"{self._alias}.{target}({', '.join(all_args)})"

    def _lower_reduction(
        self, op: str, node: PyExprNode, var_env: dict[str, str]
    ) -> str:
        args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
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
                return f"ca.sum1({args_lowered[0]})"
            if axis == 0:
                return f"ca.sum2({args_lowered[0]})"
            return f"ca.sum({args_lowered[0]}, {axis + 1})"

        if op == "mean":
            if axis is None:
                return f"(ca.sum1({args_lowered[0]}) / ca.numel({args_lowered[0]}))"
            if axis == 0:
                return f"(ca.sum2({args_lowered[0]}) / ca.size1({args_lowered[0]}))"
            dim = axis + 1
            return (
                f"(ca.sum({args_lowered[0]}, {dim})"
                f" / ca.size({args_lowered[0]}, {dim}))"
            )

        if op in ("max_reduce", "min_reduce"):
            fn = "ca.mmax" if op == "max_reduce" else "ca.mmin"
            if axis is not None:
                raise NotImplementedError(
                    f"CasADi backend does not support {op}() with axis={axis}. "
                    "CasADi mmax/mmin only support global (axis=None) reduction."
                )
            return f"{fn}({args_lowered[0]})"

        if op == "prod":
            if axis is None:
                return f"(ca.exp(ca.sum1(ca.log({args_lowered[0]} + 1e-300))))"
            if axis == 0:
                return f"(ca.exp(ca.sum2(ca.log({args_lowered[0]} + 1e-300))))"
            dim = axis + 1
            return f"(ca.exp(ca.sum(ca.log({args_lowered[0]} + 1e-300), {dim})))"

        raise NotImplementedError(
            f"CasADi backend does not support {op}(). "
            "CasADi has no built-in argmax/argmin function."
        )

    def _lower_list(self, node: PyExprNode, var_env: dict[str, str]) -> str:
        items = node.items or []
        if not items:
            return f"{self._alias}.DM([])"
        lowered = [self.lower_expr(item, var_env) for item in items]
        return f"{self._alias}.vertcat({', '.join(lowered)})"
