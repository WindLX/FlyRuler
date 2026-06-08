"""NumPy backend for FlyRuler CodeGen.

Generates pure-Python source code that uses NumPy operations.
The generated code is a self-contained module with zero tree-walking
overhead — all expressions are inlined as native Python arithmetic
and ``np.*`` calls.

Structural code generation (unpack/pack, block functions, system-level
orchestration) is inherited from ``StructuralCodeGen``.
"""

from __future__ import annotations

from fly_ruler_core._core import PyExprNode, get_op_spec
from fly_ruler_core.codegen.structural_codegen import StructuralCodeGen


class NumPyCodeGen(StructuralCodeGen):
    """Code generator targeting NumPy.

    Usage::

        gen = NumPyCodeGen()
        module = gen.generate(plan, resource_map=...)
        model = CompiledModel(module, plan)
        xdot, y, effects = model.continuous_fn(t, x0, xd0, u0, p0)
    """

    # ------------------------------------------------------------------
    # Backend identity hooks
    # ------------------------------------------------------------------

    @property
    def name(self) -> str:
        return "numpy"

    @property
    def _alias(self) -> str:
        return "np"

    @property
    def _import(self) -> str:
        return "import numpy as np"

    # ------------------------------------------------------------------
    # Op → inline Python expression builder.
    # Keys are FlyRuler op names whose lowering syntax is "builtin".
    # ------------------------------------------------------------------

    _BUILTIN_OPS: dict[str, str] = {
        "add": "({} + {})",
        "sub": "({} - {})",
        "mul": "({} * {})",
        "truediv": "({} / {})",
        "matmul": "({} @ {})",
        "neg": "(-{})",
    }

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
            return f"np.array([])  # unknown kind: {kind}"

    def _lower_signal(self, node: PyExprNode, var_env: dict[str, str]) -> str:
        """Lower a signal node to a variable reference."""
        path = node.path or ""
        name = node.name or ""

        # Try path first, then name
        if path and path in var_env:
            return var_env[path]
        if name and name in var_env:
            return var_env[name]

        # Inner expression (expression-valued signal)
        inner = node.expr
        if inner is not None:
            return self.lower_expr(inner, var_env)

        raise KeyError(f"No variable mapping for signal '{path or name}'")

    def _lower_literal(self, node: PyExprNode) -> str:
        """Lower a literal to a Python numeric expression.

        Scalars produce bare ``float(v)`` / ``int(v)`` so that stacking
        e.g. ``[float(v1), float(v2)]`` yields a 1-D array instead of a
        column vector.  Arrays use ``np.array(...)``.
        """
        value = node.value
        if value is None:
            return "np.array([])"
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
            return "0.0"

        # --- Builtin ops with special syntax ---
        if op in self._BUILTIN_OPS:
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            tmpl = self._BUILTIN_OPS[op]
            return tmpl.format(*args_lowered)

        # --- pow ---
        if op == "pow":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return f"np.power({args_lowered[0]}, {args_lowered[1]})"

        # --- getitem ---
        if op == "getitem":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            # Handle Python slice objects (e.g. buffer[:-1], buffer[1:])
            if len(args_lowered) >= 2:
                index_node = (node.args or [None])[1]
                if index_node is not None and index_node.kind == "literal":
                    val = index_node.value
                    if isinstance(val, dict) and val.get("_type") == "slice":
                        start = val.get("start")
                        stop = val.get("stop")
                        step = val.get("step")
                        # Build Python slice string: start:stop or start:stop:step
                        s_start = str(start) if start is not None else ""
                        s_stop = str(stop) if stop is not None else ""
                        if step is not None:
                            slice_str = f"{s_start}:{s_stop}:{step}"
                        else:
                            slice_str = f"{s_start}:{s_stop}"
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
                # Return bare value — building-blocks (from _literal_py) are
                # bare Python numbers, and arithmetic on them produces
                # Python numbers.  fr.math.vector([...]) wraps the result.
                return args_lowered[0]
            if op == "flatten":
                return f"{self._alias}.asarray({args_lowered[0]}).flatten()"

        # --- ste: straight-through estimator, identity in forward pass ---
        # ste(fwd, bwd) = fwd (gradient semantics handled by AD framework, not codegen)
        if op == "ste":
            args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
            return args_lowered[0]  # forward value is the first arg

        # --- All other ops: dispatch to np.<backend_name>(...) ---
        spec = get_op_spec(op)
        target = spec.backend_name or spec.name
        # Map numpy-incompatible names
        # numpy uses linalg.<fn> for norm, det, inv, solve
        _LINALG_PREFIX = {"norm", "det", "inv", "solve"}
        if target in _LINALG_PREFIX:
            target = f"linalg.{target}"

        args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
        kwargs = node.kwargs or {}

        # For concatenate/stack/sum: axis kwarg should be a plain int, not
        # np.array([0]) or np.array([]).  None / [] means "no axis" → omit.
        kwargs_lowered: dict[str, str] = {}
        for k, v in kwargs.items():
            if k == "axis" and v.kind == "literal":
                val = v.value
                if val is None or (isinstance(val, list) and len(val) == 0):
                    # None or empty list → omit axis kwarg entirely
                    pass
                elif isinstance(val, int | float):
                    kwargs_lowered[k] = str(int(val))
                else:
                    kwargs_lowered[k] = self.lower_expr(v, var_env)
            else:
                kwargs_lowered[k] = self.lower_expr(v, var_env)

        all_args = args_lowered + [f"{k}={v}" for k, v in kwargs_lowered.items()]
        return f"np.{target}({', '.join(all_args)})"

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
        """Lower a list node."""
        items = node.items or []
        lowered = [self.lower_expr(item, var_env) for item in items]
        return "[" + ", ".join(lowered) + "]"

    def _lower_resource(self, node: PyExprNode) -> str:
        """Lower a resource node."""
        path = node.path or ""
        return f"_RESOURCES[{path!r}]"

    # ------------------------------------------------------------------
    # Literal Python representation (NumPy-specific)
    # ------------------------------------------------------------------

    def _literal_py(self, value: object) -> str:
        """Convert a Python value to a literal expression.

        * int → bare Python int (used as array indices, e.g. ``g0[0]``).
        * float → ``np.float64(1.0)`` — 0-d NumPy scalar that broadcasts
          correctly with array operations.
        * bool → bare Python bool.
        * Lists → ``np.array([...])``.
        * Strings → Python-string repr.
        * numpy arrays → ``np.array(...)`` via ``.tolist()``.
        """
        if isinstance(value, bool):
            return repr(value)
        if isinstance(value, int):
            return repr(value)
        if isinstance(value, float):
            return f"np.float64({value!r})"
        if isinstance(value, list):
            return self._list_to_np(value)
        if isinstance(value, str):
            return repr(value)
        # numpy array or similar
        if hasattr(value, "tolist"):
            return self._list_to_np(value.tolist())
        return f"np.array({value!r})"

    def _list_to_np(self, lst: list) -> str:
        """Convert a nested Python list to np.array(...) code."""
        if not lst:
            return "np.array([])"
        flat = self._flatten_list(lst, 0)
        return f"np.array({flat})"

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
    # the resource_init.jinja2 template.  The default property values
    # (_resource_init_backend_type="numpy", _resource_init_backend_module="numpy",
    # _resource_init_local_alias="_np") match NumPy exactly.
