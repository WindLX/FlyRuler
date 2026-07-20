"""Shared expression lowering base for NumPy-like codegen backends.

NumPy and JAX share the vast majority of their lowering logic.  This module
extracts that shared logic so that ``NumPyCodeGen`` and ``JAXCodeGen`` only
need to supply their module alias, literal formatting, and any backend-specific
template overrides.

CasADi lowering is intentionally **not** included here because its API differs
significantly (``ca.mtimes`` instead of ``@``, ``ca.vertcat`` instead of
``concatenate``, ``ca.DM``/``ca.SX`` literals, etc.).
"""

from __future__ import annotations

from abc import abstractmethod

from .._core import PyExprNode, get_op_spec
from .expr_common import ExpressionLoweringCommon


class NumPyLikeExpressionLowerer(ExpressionLoweringCommon):
    """Base class for NumPy/JAX expression lowering.

    Subclasses must define ``_alias`` and ``_literal_py``.  They may also
    override ``_LINALG_PREFIX`` to control which ops are dispatched under
    ``linalg.``.
    """

    # NumPy-incompatible names that live under the linalg submodule.
    _LINALG_PREFIX: frozenset[str] = frozenset({"norm", "det", "inv", "solve"})
    _NAME_MAP: dict[str, str] = {
        "if_else": "where",
        "greater_than": "greater",
        "less_than": "less",
        "logic_and": "logical_and",
        "logic_or": "logical_or",
        "logic_not": "logical_not",
    }

    # Operator overloads whose syntax is just Python operators.
    _BUILTIN_OPS: dict[str, str] = {
        "add": "({} + {})",
        "sub": "({} - {})",
        "mul": "({} * {})",
        "truediv": "({} / {})",
        "matmul": "({} @ {})",
        "neg": "(-{})",
    }

    @property
    @abstractmethod
    def _alias(self) -> str:
        """Backend alias in generated code, e.g. ``'np'`` or ``'jnp'``."""
        ...

    @abstractmethod
    def _literal_py(self, value: object) -> str:
        """Convert a Python value to a backend-specific literal expression."""
        ...

    def _empty_array_expr(self) -> str:
        return f"{self._alias}.array([])"

    def _lower_expr(self, node: PyExprNode, var_env: dict[str, str]) -> str:
        """Lower an expression node."""
        op = node.op
        if op is None:
            raise ValueError("Expr node has no op")

        # --- const ---
        if op == "const":
            node_args = node.args
            if node_args:
                val = node_args[0].value
                if val is not None:
                    return self._literal_py(val)
            return "0.0"

        # --- Builtin ops with special syntax ---
        if op in self._BUILTIN_OPS:
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            tmpl = self._BUILTIN_OPS[op]
            return tmpl.format(*args_lowered)

        # --- pow ---
        if op == "pow":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return f"{self._alias}.power({args_lowered[0]}, {args_lowered[1]})"

        # --- getitem ---
        if op == "getitem":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            if len(args_lowered) >= 2:
                index_node = (node.args or [])[1]
                if index_node is not None and index_node.kind == "literal":
                    val = index_node.value
                    slice_str = self._slice_literal(val)
                    if slice_str is not None:
                        return f"{args_lowered[0]}[{slice_str}]"
            return f"{args_lowered[0]}[{args_lowered[1]}]"

        # --- transpose ---
        if op == "transpose":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return f"{args_lowered[0]}.T"

        # --- resource_call ---
        if op == "resource_call":
            return self._lower_resource_call(node, var_env)

        # --- vector / matrix / scalar / flatten ---
        if op in ("vector", "matrix", "scalar", "flatten"):
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            if not args_lowered:
                return f"{self._alias}.array([])"
            if op == "vector":
                return f"{self._alias}.asarray({args_lowered[0]}).flatten()"
            if op == "matrix":
                return f"{self._alias}.asarray({args_lowered[0]})"
            if op == "scalar":
                return args_lowered[0]
            if op == "flatten":
                return f"{self._alias}.asarray({args_lowered[0]}).flatten()"

        # --- ste: straight-through estimator ---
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
            args = [self.lower_expr(a, var_env) for a in (node.args or [])]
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

        args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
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
                    kwargs_lowered[k] = self.lower_expr(v, var_env)
            else:
                kwargs_lowered[k] = self.lower_expr(v, var_env)

        all_args = args_lowered + [f"{k}={v}" for k, v in kwargs_lowered.items()]
        return f"{self._alias}.{target}({', '.join(all_args)})"
