"""JAX backend for FlyRuler CodeGen.

Generates pure-Python source code that uses JAX NumPy operations.
The generated code is a self-contained module where all expressions
are inlined as ``jnp.*`` calls.

Structural code generation (unpack/pack, block functions, system-level
orchestration) is inherited from ``StructuralCodeGen``.

Notes
-----
JAX intentionally mirrors the NumPy API, so this backend is nearly
identical to ``NumPyCodeGen`` — only the import alias and function
prefix differ (``jnp`` instead of ``np``).
"""

from __future__ import annotations

from collections.abc import Callable

from fly_ruler_core._core import PyExprNode, get_op_spec
from fly_ruler_core.codegen.structural_codegen import StructuralCodeGen

_EM = Callable[[str], None]


class JAXCodeGen(StructuralCodeGen):
    """Code generator targeting JAX (jax.numpy).

    Usage::

        gen = JAXCodeGen()
        module = gen.generate(plan, resource_map=...)
        model = CompiledModel(module, plan)

        # The generated continuous_fn accepts/takes jax.Array
        xdot, xd_next, y, effects = model.continuous_fn(t, x0, xd0, u0, p0)
    """

    # ------------------------------------------------------------------
    # Backend identity hooks
    # ------------------------------------------------------------------

    @property
    def name(self) -> str:
        return "jax"

    @property
    def _alias(self) -> str:
        return "jnp"

    @property
    def _import(self) -> str:
        return "import jax.numpy as jnp"

    def _emit_extra_imports(self, w: _EM) -> None:
        """Emit JAX-specific extra imports for lax.scan."""
        w("import jax")
        w("import jax.lax as lax")
        w("")

    # ------------------------------------------------------------------
    # Template override — JAX uses discrete_fn_scan.jinja2
    # ------------------------------------------------------------------

    @property
    def _discrete_fn_template(self) -> str:
        return "discrete_fn_scan.jinja2"

    # ------------------------------------------------------------------
    # Op → inline Python expression builder.
    # JAX supports the same Python operator overloading as NumPy.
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
            return f"{self._alias}.array([])  # unknown kind: {kind}"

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
        """Lower a literal to a Python numeric expression.

        Scalars produce bare ``float(v)`` / ``int(v)`` so that stacking
        e.g. ``[float(v1), float(v2)]`` yields a 1-D array instead of a
        column vector.  Arrays use ``jnp.array(...)``.
        """
        value = node.value
        if value is None:
            return f"{self._alias}.array([])"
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

        # --- All other ops: dispatch to jnp.<backend_name>(...) ---
        spec = get_op_spec(op)
        target = spec.backend_name or spec.name
        # Map numpy-incompatible names
        # jax.numpy uses linalg.<fn> for norm, det, inv, solve
        _LINALG_PREFIX = {"norm", "det", "inv", "solve"}
        if target in _LINALG_PREFIX:
            target = f"linalg.{target}"

        args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
        kwargs = node.kwargs or {}
        kwargs_lowered: dict[str, str] = {}
        for k, v in kwargs.items():
            if k == "axis" and v.kind == "literal":
                val = v.value
                if isinstance(val, int | float):
                    kwargs_lowered[k] = str(int(val))
                elif val is None or (isinstance(val, list) and len(val) == 0):
                    # None or empty list → omit axis kwarg entirely
                    pass
                else:
                    kwargs_lowered[k] = self.lower_expr(v, var_env)
            else:
                kwargs_lowered[k] = self.lower_expr(v, var_env)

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
        """Lower a list node."""
        items = node.items or []
        lowered = [self.lower_expr(item, var_env) for item in items]
        return "[" + ", ".join(lowered) + "]"

    def _lower_resource(self, node: "PyExprNode") -> str:
        """Lower a resource node."""
        path = node.path or ""
        return f"_RESOURCES[{path!r}]"

    # ------------------------------------------------------------------
    # Literal Python representation (JAX-specific)
    # ------------------------------------------------------------------

    def _literal_py(self, value: object) -> str:
        """Convert a Python value to a literal expression.

        * int → bare Python int (used as array indices).
        * float → ``jnp.float64(1.0)`` — 0-d JAX scalar that broadcasts
          correctly with array operations.
        * bool → bare Python bool.
        * Lists → ``jnp.array([...])``.
        * Strings → Python-string repr.
        * numpy arrays → ``jnp.array(...)`` via ``.tolist()``.
        """
        if isinstance(value, bool):
            return repr(value)
        if isinstance(value, int):
            return repr(value)
        if isinstance(value, float):
            return f"jnp.float64({value!r})"
        if isinstance(value, list):
            return self._list_to_jnp(value)
        if isinstance(value, str):
            return repr(value)
        if hasattr(value, "tolist"):
            return self._list_to_jnp(value.tolist())
        return f"{self._alias}.array({value!r})"

    def _list_to_jnp(self, lst: list) -> str:
        """Convert a nested Python list to jnp.array(...) code."""
        if not lst:
            return f"{self._alias}.array([])"
        flat = self._flatten_list(lst, 0)
        return f"{self._alias}.array({flat})"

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
    # the resource_init.jinja2 template.  JAX uses the "numpy" backend_type
    # since jax.numpy mirrors the NumPy API.

    @property
    def _resource_init_backend_module(self) -> str:
        return "jax.numpy"

    @property
    def _resource_init_local_alias(self) -> str:
        return "_jnp"
