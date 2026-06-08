"""CasADi backend for FlyRuler CodeGen.

Generates pure-Python source code that uses CasADi operations.
The generated code produces ``ca.SX`` / ``ca.DM`` symbolic expressions,
enabling automatic differentiation and optimization via CasADi.

Structural code generation (unpack/pack, block functions, system-level
orchestration) is inherited from ``StructuralCodeGen``.

Key differences from NumPy
--------------------------
- ``matmul`` → ``ca.mtimes(a, b)`` (CasADi's matrix multiplication)
- ``flatten`` → ``ca.vec(x)``
- ``reshape`` → ``ca.reshape(x, r, c)`` (unpacked args, no tuple!)
- ``concatenate`` → ``ca.vertcat(*parts)`` (varargs, no axis keyword)
- ``zeros`` → ``ca.DM.zeros(n)`` (integer args, no tuple)
- Scalar literal → ``ca.SX(1.0)``
- Array literal → ``ca.DM([[1, 2], [3, 4]])``
- Resource interpolation → ``ca.interpolant``
"""

from __future__ import annotations

import re

from fly_ruler_core._core import PyExprNode, get_op_spec
from fly_ruler_core.codegen.structural_codegen import StructuralCodeGen

# Regex to parse a Python tuple-of-ints string, e.g. "(2, 3)" or "(3,)"
_SHAPE_RE = re.compile(r"^\((\s*\d+\s*,)*(\s*\d+\s*)?\)$")


class CasADiCodeGen(StructuralCodeGen):
    """Code generator targeting CasADi.

    Usage::

        gen = CasADiCodeGen()
        module = gen.generate(plan, resource_map=...)
        model = CompiledModel(module, plan)

        # Use with CasADi Opti for optimization
        opti = ca.Opti()
        x_var = opti.variable(model.n_x)
        xdot, _, y, _ = model.continuous_fn(0.0, x_var, xd0, u0, p0)
    """

    # ------------------------------------------------------------------
    # Backend identity hooks
    # ------------------------------------------------------------------

    @property
    def name(self) -> str:
        return "casadi"

    # ------------------------------------------------------------------
    # Backend function-name overrides for CasADi API differences
    # ------------------------------------------------------------------

    @property
    def _norm_fn(self) -> str:
        return "norm_2"

    @property
    def _array_fn(self) -> str:
        return "vertcat"

    @property
    def _concat_fn(self) -> str:
        return "vertcat"

    @property
    def _where_fn(self) -> str:
        return "if_else"

    @property
    def _alias(self) -> str:
        return "ca"

    @property
    def _import(self) -> str:
        return "import casadi as ca"

    # ------------------------------------------------------------------
    # CasADi-specific builtin ops.
    # - matmul uses ca.mtimes (CasADi doesn't support ``@`` on SX)
    # ------------------------------------------------------------------

    _BUILTIN_OPS: dict[str, str] = {
        "add": "({} + {})",
        "sub": "({} - {})",
        "mul": "({} * {})",
        "truediv": "({} / {})",
        "matmul": "{}.mtimes({}, {})",  # ca.mtimes(a, b)
        "neg": "(-{})",
    }

    # CasADi-specific backend name overrides for op → CasADi function mapping.
    # NumPy names that differ in CasADi:
    #   abs→fabs,
    #   max/min→fmax/fmin (element-wise, CasADi has no maximum/minimum),
    #   max_reduce/min_reduce→mmax/mmin (reduction along axis)
    # NOTE: sum/mean/prod/argmax/argmin are NOT mapped here — they have
    #   explicit dispatch in _lower_expr() that handles the axis kwarg.
    _CASADI_NAME_MAP: dict[str, str] = {
        "abs": "fabs",
        "maximum": "fmax",  # fr.math.max(a, b) — element-wise binary max
        "minimum": "fmin",  # fr.math.min(a, b) — element-wise binary min
        "max_reduce": "mmax",  # fr.math.max_reduce(x) — reduction max
        "min_reduce": "mmin",  # fr.math.min_reduce(x) — reduction min
        "hadamard": "times",  # element-wise product (ca.times)
        # Comparison ops — CasADi uses short names (gt/lt/ge/le)
        "greater_than": "gt",   # ca.gt(x, y)
        "less_than": "lt",      # ca.lt(x, y)
        "greater_equal": "ge",  # ca.ge(x, y)
        "less_equal": "le",     # ca.le(x, y)
    }

    # ------------------------------------------------------------------
    # Shape helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _shape_unpack(shape: str) -> str:
        """Convert a Python tuple string like ``"(3,)"`` or ``"(2, 3)"``
        into comma-separated integers for CasADi's positional args.

        ``"(3,)"`` → ``"3, 1"``   (CasADi reshape needs at least 2 args)
        ``"(2, 3)"`` → ``"2, 3"``
        ``"(0,)"`` → ``"0, 1"``
        """
        if not _SHAPE_RE.match(shape):
            return shape  # pass through if not a simple tuple
        # Strip outer parens
        inner = shape.strip("()").strip()
        if not inner:
            return shape  # empty tuple, shouldn't happen
        # Split by comma, strip whitespace
        dims = [d.strip() for d in inner.split(",") if d.strip()]
        if len(dims) == 1:
            # CasADi reshape requires at least 2 args
            return f"{dims[0]}, 1"
        return ", ".join(dims)

    @staticmethod
    def _shape_to_1d_size(shape: str) -> str:
        """Extract the first element from a 1-D shape string.

        ``"(3,)"`` → ``"3"``
        ``"(0,)"`` → ``"0"``
        """
        inner = shape.strip("()").strip()
        if not inner:
            return "0"
        return inner.split(",")[0].strip()

    # ------------------------------------------------------------------
    # Hook overrides for CasADi's unique API
    # ------------------------------------------------------------------

    def _header(self) -> str:
        return '"""Auto-generated by FlyRuler CodeGen (CasADi backend)."""'

    def _zeros(self, shape: str) -> str:
        """Emit ``ca.DM.zeros(n)`` or ``ca.DM.zeros(r, c)``.

        CasADi DM.zeros takes positional integer args, not a tuple.
        """
        dims = self._shape_unpack(shape)
        return f"{self._alias}.DM.zeros({dims})"

    def _ones(self, shape: str) -> str:
        """Emit ``ca.DM.ones(n)`` or ``ca.DM.ones(r, c)``."""
        dims = self._shape_unpack(shape)
        return f"{self._alias}.DM.ones({dims})"

    def _asarray(self, expr: str) -> str:
        """CasADi has no ``asarray`` — convert via ``ca.vec(ca.vertcat(...))``
        when the expression is a scalar, or ``ca.DM(expr)`` for lists.
        """
        return f"{self._alias}.DM({expr})"

    def _asarray_reshape_minus_one(self, expr: str) -> str:
        """Flatten via ``ca.vec`` — CasADi's equivalent of ``reshape(-1)``."""
        return f"{self._alias}.vec({expr})"

    def _reshape(self, expr: str, shape: str) -> str:
        """Emit ``ca.reshape(x, r, c)`` — unpacked args, no tuple!"""
        dims = self._shape_unpack(shape)
        return f"{self._alias}.reshape({expr}, {dims})"

    def _concatenate(self, parts: str, axis: int = 0) -> str:
        """Emit ``ca.vertcat(*parts)`` or ``ca.horzcat(*parts)``."""
        if axis == 0:
            return f"{self._alias}.vertcat(*{parts})"
        return f"{self._alias}.horzcat(*{parts})"

    def _vector(self, expr: str) -> str:
        """Convert to a 1-D vector expression."""
        return f"{self._alias}.vec({self._alias}.vertcat({expr}))"

    def _matrix(self, expr: str) -> str:
        """Convert to a 2-D matrix expression."""
        return f"{self._alias}.DM({expr})"

    def _scalar(self, value: str) -> str:
        """Create a scalar symbolic value."""
        return f"{self._alias}.SX({value})"

    def _flatten(self, expr: str) -> str:
        """Flatten via ``ca.vec``."""
        return f"{self._alias}.vec({expr})"

    # ------------------------------------------------------------------
    # Expression lowering
    # ------------------------------------------------------------------

    def lower_expr(
        self,
        node: PyExprNode,
        var_env: dict[str, str],
    ) -> str:
        """Recursively lower a PyExprNode to a Python expression string."""
        kind = node.kind

        if kind == "signal":
            return self._lower_signal(node, var_env)
        elif kind == "literal":
            return self._lower_literal(node)
        elif kind == "expr":
            return self._lower_expr(node, var_env)
        elif kind == "list":
            return self._lower_list(node, var_env)
        elif kind == "resource":
            return self._lower_resource(node)
        else:
            return f"{self._alias}.DM([])  # unknown kind: {kind}"

    def _lower_signal(self, node: PyExprNode, var_env: dict[str, str]) -> str:
        """Lower a signal node to a variable reference."""
        path = node.path or ""
        name = node.name or ""

        if path and path in var_env:
            return var_env[path]
        if name and name in var_env:
            return var_env[name]

        inner = node.expr
        if inner is not None:
            return self.lower_expr(inner, var_env)

        raise KeyError(f"No variable mapping for signal '{path or name}'")

    def _lower_literal(self, node: "PyExprNode") -> str:
        """Lower a literal to a CasADi expression."""
        value = node.value
        if value is None:
            return f"{self._alias}.DM([])"
        return self._literal_py(value)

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
            return f"{self._alias}.SX(0.0)"

        # --- Builtin ops with special syntax ---
        if op in self._BUILTIN_OPS:
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            tmpl = self._BUILTIN_OPS[op]
            if op == "matmul":
                # ca.mtimes(a, b) — inject alias
                return tmpl.format(self._alias, *args_lowered)
            return tmpl.format(*args_lowered)

        # --- pow ---
        if op == "pow":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return f"{self._alias}.power({args_lowered[0]}, {args_lowered[1]})"

        # --- getitem ---
        if op == "getitem":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            if len(args_lowered) >= 2:
                index_node = (node.args or [None])[1]
                if index_node is not None and index_node.kind == "literal":
                    val = index_node.value
                    if isinstance(val, dict) and val.get("_type") == "slice":
                        start = val.get("start")
                        stop = val.get("stop")
                        step = val.get("step")
                        s_start = str(start) if start is not None else ""
                        s_stop = str(stop) if stop is not None else ""
                        if step is not None:
                            slice_str = f"{s_start}:{s_stop}:{step}"
                        else:
                            slice_str = f"{s_start}:{s_stop}"
                        return f"{args_lowered[0]}[{slice_str}]"
                    if isinstance(val, int):
                        # Bare int index — CasADi can't index with symbols
                        return f"{args_lowered[0]}[{val}]"
            return f"{args_lowered[0]}[{args_lowered[1]}]"

        # --- transpose ---
        if op == "transpose":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return f"{args_lowered[0]}.T"

        # --- resource_call ---
        if op == "resource_call":
            return self._lower_resource_call(node, var_env)

        # --- vector / matrix / scalar / flatten / concatenate ---
        if op in ("vector", "matrix", "scalar", "flatten", "concatenate"):
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            if not args_lowered:
                return f"{self._alias}.DM([])"
            if op == "vector":
                return f"{self._alias}.vec({self._alias}.vertcat({args_lowered[0]}))"
            if op == "matrix":
                # ca.DM() converts to a numeric matrix, destroying symbolic
                # expressions. Use ca.reshape() instead to preserve
                # symbolic nature and produce the correct 2-D shape.
                # The input is a list-of-lists or vertcat of rows.
                # We need to flatten then reshape.
                # Strategy: ca.reshape(ca.vertcat(flattened_rows), r, c)
                # Extract the list children to count rows and cols if possible
                first = (node.args or [None])[0]
                if first is not None and first.kind == "list":
                    items = first.items or []
                    n_rows = len(items)
                    # Each row is assumed to be a vector — we flatten via vertcat
                    # and reshape to (n_rows, -1)
                    if n_rows > 0:
                        return (
                            f"{self._alias}.reshape("
                            f"{self._alias}.vertcat({args_lowered[0]}), "
                            f"{n_rows}, -1)"
                        )
                # Fallback: reshape the vertcat, caller provides dims
                return (
                    f"{self._alias}.reshape("
                    f"{self._alias}.vertcat({args_lowered[0]}), -1, 1)"
                )
            if op == "scalar":
                return f"{self._alias}.SX({args_lowered[0]})"
            if op == "flatten":
                return f"{self._alias}.vec({args_lowered[0]})"
            if op == "concatenate":
                # args[0] is the list of arrays; extract children directly.
                # Use vertcat(varargs) — CasADi's equivalent of concatenate.
                first = (node.args or [None])[0]
                if first is not None and first.kind == "list":
                    items = first.items or []
                    lowered = [self.lower_expr(item, var_env) for item in items]
                    if lowered:
                        return f"{self._alias}.vertcat({', '.join(lowered)})"
                    return f"{self._alias}.DM([])"
                return f"{self._alias}.vertcat({args_lowered[0]})"

        # --- clip: CasADi has no ca.clip, use ca.fmax(ca.fmin(x, upper), lower) ---
        if op == "clip":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            if len(args_lowered) == 3:
                x, lower, upper = args_lowered
                return f"{self._alias}.fmax({self._alias}.fmin({x}, {upper}), {lower})"
            return f"{self._alias}.DM([])"

        # --- norm: CasADi norm_2 is fine, but norm also needs norm_1 and norm_fro ---
        if op == "norm":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            kwargs = node.kwargs or {}
            # Check if an explicit ord kwarg requests L1 or Frobenius norm
            ord_node = kwargs.get("ord")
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
            # Default: L2 norm
            return f"ca.norm_2({args_lowered[0]})"

        # --- Reduction ops: sum, mean, prod, max_reduce, min_reduce, argmax, argmin ---
        # CasADi has no mean/prod/argmax/argmin built-in, and its sum/mmax/mmin
        # API differs significantly from NumPy's (positional dim, no axis kwarg).
        # We handle axis dispatch explicitly, like norm above.
        if op in (
            "sum",
            "mean",
            "prod",
            "max_reduce",
            "min_reduce",
            "argmax",
            "argmin",
        ):
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            kwargs = node.kwargs or {}
            axis_node = kwargs.get("axis")

            # Determine axis value: None means "reduce all", int means specific axis.
            # The IR stores axis=None as literal None or empty list [].
            axis: int | None = None
            if axis_node is not None and axis_node.kind == "literal":
                val = axis_node.value
                if val is None or (isinstance(val, list) and len(val) == 0):
                    axis = None
                elif isinstance(val, int | float):
                    axis = int(val)

            # ---- sum ----
            if op == "sum":
                if axis is None:
                    return f"ca.sum1({args_lowered[0]})"
                elif axis == 0:
                    # sum over rows → sum2 (CasADi dim 1)
                    return f"ca.sum2({args_lowered[0]})"
                else:
                    # ca.sum(x, dim) with 1-based dim (axis+1)
                    return f"ca.sum({args_lowered[0]}, {axis + 1})"

            # ---- mean ----
            if op == "mean":
                # CasADi has no mean built-in: mean = sum / count
                if axis is None:
                    return f"(ca.sum1({args_lowered[0]}) / ca.numel({args_lowered[0]}))"
                elif axis == 0:
                    # sum2 sums over rows (dim 1) → divide by size in dim 0
                    return f"(ca.sum2({args_lowered[0]}) / ca.size1({args_lowered[0]}))"
                else:
                    dim = axis + 1  # 1-based
                    return (
                        f"(ca.sum({args_lowered[0]}, {dim})"
                        f" / ca.size({args_lowered[0]}, {dim}))"
                    )

            # ---- max_reduce / min_reduce ----
            if op in ("max_reduce", "min_reduce"):
                fn = "ca.mmax" if op == "max_reduce" else "ca.mmin"
                if axis is not None:
                    raise NotImplementedError(
                        f"CasADi backend does not support {op}() with axis={axis}. "
                        f"CasADi mmax/mmin only support global (axis=None) reduction."
                    )
                return f"{fn}({args_lowered[0]})"

            # ---- prod ----
            if op == "prod":
                # CasADi has no prod built-in.
                # Implement as exp(sum(log(x + eps))) for numerical stability.
                # Only valid for non-negative inputs (common in simulation).
                if axis is None:
                    return (
                        f"(ca.exp(ca.sum1(ca.log({args_lowered[0]} + 1e-300))))"
                    )
                elif axis == 0:
                    return (
                        f"(ca.exp(ca.sum2(ca.log({args_lowered[0]} + 1e-300))))"
                    )
                else:
                    dim = axis + 1  # 1-based
                    return (
                        f"(ca.exp(ca.sum(ca.log({args_lowered[0]} + 1e-300)"
                        f", {dim})))"
                    )

            # ---- argmax / argmin ----
            if op in ("argmax", "argmin"):
                raise NotImplementedError(
                    f"CasADi backend does not support {op}(). "
                    "CasADi has no built-in argmax/argmin function."
                )

        # --- radians / degrees: CasADi has no top-level functions.
        # Use explicit multiplication: x * pi/180 or x * 180/pi.
        # ca.pi is available as a symbolic constant.
        if op == "radians":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return f"({args_lowered[0]} * ca.pi / 180.0)"
        if op == "degrees":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return f"({args_lowered[0]} * 180.0 / ca.pi)"

        # --- round: CasADi has no round built-in.
        # Use floor(x + 0.5) as a standard workaround.
        if op == "round":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return f"(ca.floor({args_lowered[0]} + 0.5))"

        # --- stop_gradient: CasADi's stop_diff is MX-only, not available on SX.
        # Pass through as identity (no gradient can be stopped in SX graph).
        # Users targeting CasADi Opti should use MX-level stop_diff directly.
        if op == "stop_gradient":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return args_lowered[0]

        # --- ste: straight-through estimator, identity in forward pass ---
        # ste(fwd, bwd) = fwd (backward pass uses bwd, not handled by codegen)
        if op == "ste":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return args_lowered[0]

        # --- All other ops: dispatch to ca.<op_name>(...) ---
        spec = get_op_spec(op)
        target = spec.backend_name or spec.name
        # Apply CasADi-specific name remapping (abs→fabs, sum→sum1, etc.)
        target = self._CASADI_NAME_MAP.get(target, target)

        args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
        kwargs = node.kwargs or {}
        kwargs_lowered = {k: self.lower_expr(v, var_env) for k, v in kwargs.items()}

        all_args = args_lowered + [f"{k}={v}" for k, v in kwargs_lowered.items()]
        return f"{self._alias}.{target}({', '.join(all_args)})"

    def _lower_resource_call(self, node: PyExprNode, var_env: dict[str, str]) -> str:
        """Lower a resource_call expression."""
        resource_node = (node.kwargs or {}).get("resource")
        if resource_node is None or resource_node.kind != "resource":
            raise ValueError("resource_call requires a resource declaration in kwargs.")
        resource_path = resource_node.path or ""

        args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
        args_str = ", ".join(args_lowered)
        return f"_RESOURCES[{resource_path!r}]([{args_str}])"

    def _lower_list(self, node: PyExprNode, var_env: dict[str, str]) -> str:
        """Lower a list node to a CasADi vertical concatenation."""
        items = node.items or []
        if not items:
            return f"{self._alias}.DM([])"
        lowered = [self.lower_expr(item, var_env) for item in items]
        return f"{self._alias}.vertcat({', '.join(lowered)})"

    def _lower_resource(self, node: "PyExprNode") -> str:
        """Lower a resource node."""
        path = node.path or ""
        return f"_RESOURCES[{path!r}]"

    # ------------------------------------------------------------------
    # Literal Python representation (CasADi-specific)
    # ------------------------------------------------------------------

    def _literal_py(self, value: object) -> str:
        """Convert a Python value to a CasADi literal expression.

        * int → bare Python int (used as array indices, e.g. ``g0[0]``).
          CasADi DM/SX can't be indexed with symbolic expressions.
        * float → ``ca.SX(1.0)``
        * bool → ``ca.SX(True)``
        * Arrays → ``ca.DM([[1, 2], [3, 4]])``
        """
        if isinstance(value, bool):
            return f"{self._alias}.SX({value})"
        if isinstance(value, int):
            return repr(value)
        if isinstance(value, float):
            return f"{self._alias}.SX({value!r})"
        if isinstance(value, list):
            return self._list_to_dm(value)
        if isinstance(value, str):
            return repr(value)
        if hasattr(value, "tolist"):
            return self._list_to_dm(value.tolist())
        return f"{self._alias}.DM({value!r})"

    def _list_to_dm(self, lst: list) -> str:
        """Convert a nested Python list to ``ca.DM([[1, 2], [3, 4]])`` code."""
        if not lst:
            return f"{self._alias}.DM([])"
        flat = self._flatten_list(lst, 0)
        return f"{self._alias}.DM({flat})"

    def _flatten_list(self, lst: list, depth: int) -> str:
        """Recursively format a nested list."""
        if not isinstance(lst, list):
            return repr(lst)
        items = [self._flatten_list(item, depth + 1) for item in lst]
        return "[" + ", ".join(items) + "]"

    # ------------------------------------------------------------------
    # Resource initialization (delegated to shared Jinja2 template)
    # ------------------------------------------------------------------
    # _emit_resource_init is implemented in StructuralCodeGen via
    # the resource_init.jinja2 template.  CasADi's default property values
    # (_resource_init_backend_type="casadi", _resource_init_backend_module="casadi",
    # _resource_init_local_alias="_ca") match CasADi exactly.
