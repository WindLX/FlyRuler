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

from typing import TYPE_CHECKING, Any

from fly_ruler_core._core import get_op_spec
from fly_ruler_core.codegen.structural_codegen import StructuralCodeGen

if TYPE_CHECKING:
    from fly_ruler_core._core import PyExprNode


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

    def _emit_extra_imports(self, w: Any) -> None:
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
        node: "PyExprNode",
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

    def _lower_signal(self, node: "PyExprNode", var_env: dict[str, str]) -> str:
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
        """Lower a literal to jnp.array(...) code."""
        value = node.value
        if value is None:
            return f"{self._alias}.array([])"
        return self._literal_py(value)

    def _lower_expr(self, node: "PyExprNode", var_env: dict[str, str]) -> str:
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
            return f"{self._alias}.array([0.0])"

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
                return f"{self._alias}.asarray([{args_lowered[0]}])"
            if op == "flatten":
                return f"{self._alias}.asarray({args_lowered[0]}).flatten()"

        # --- All other ops: dispatch to jnp.<backend_name>(...) ---
        spec = get_op_spec(op)
        target = spec.backend_name or spec.name
        # Map numpy-incompatible names
        if target == "norm":
            target = "linalg.norm"

        args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
        kwargs = node.kwargs or {}
        kwargs_lowered = {k: self.lower_expr(v, var_env) for k, v in kwargs.items()}

        all_args = args_lowered + [f"{k}={v}" for k, v in kwargs_lowered.items()]
        return f"{self._alias}.{target}({', '.join(all_args)})"

    def _lower_resource_call(self, node: "PyExprNode", var_env: dict[str, str]) -> str:
        """Lower a resource_call expression."""
        resource_node = (node.kwargs or {}).get("resource")
        if resource_node is None or resource_node.kind != "resource":
            raise ValueError("resource_call requires a resource declaration in kwargs.")
        resource_path = resource_node.path or ""

        args_lowered = [self.lower_expr(a, var_env) for a in (node.args or [])]
        args_str = ", ".join(args_lowered)
        return f"_RESOURCES[{resource_path!r}]([{args_str}])"

    def _lower_list(self, node: "PyExprNode", var_env: dict[str, str]) -> str:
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

    def _literal_py(self, value: Any) -> str:
        """Convert a Python value to a jnp.array(...) literal string."""
        if isinstance(value, bool):
            return f"{self._alias}.array([{value}])"
        if isinstance(value, int | float):
            return f"{self._alias}.array([{value!r}])"
        if isinstance(value, list):
            return self._list_to_jnp(value)
        if isinstance(value, str):
            return repr(value)
        if hasattr(value, "tolist"):
            return self._list_to_jnp(value.tolist())
        return f"{self._alias}.array({value!r})"

    def _list_to_jnp(self, lst: list[Any]) -> str:
        """Convert a nested Python list to jnp.array(...) code."""
        if not lst:
            return f"{self._alias}.array([])"
        flat = self._flatten_list(lst, 0)
        return f"{self._alias}.array({flat})"

    def _flatten_list(self, lst: list[Any], depth: int) -> str:
        """Recursively format a nested list."""
        if not isinstance(lst, list):
            return repr(lst)
        items = [self._flatten_list(item, depth + 1) for item in lst]
        return "[" + ", ".join(items) + "]"

    # ------------------------------------------------------------------
    # Resource initialization (JAX-specific: uses jnp.interp)
    # ------------------------------------------------------------------

    def _emit_resource_init(
        self, w: Any, resource_map: dict[str, dict[str, Any]]
    ) -> None:
        """Emit the resource initialization function for JAX interpolators."""
        w("def _build_interpolator(data):")
        w("    import jax.numpy as _jnp")
        w("    grid_points = [_jnp.asarray(g) for g in data.get('grid_points', [])]")
        w("    values = _jnp.asarray(data.get('values', []))")
        w("    method = data.get('method', 'linear')")
        w("    n_out = data.get('n_out')")
        w("    ")
        w("    def _interpolate(coords):")
        w("        if len(coords) != len(grid_points):")
        w("            raise ValueError(")
        w(
            "                f'Expected {len(grid_points)} coordinates,"
            " got {len(coords)}')"
        )
        w("        coord = float(_jnp.asarray(coords[0]).reshape(-1)[0])")
        w("        grid = grid_points[0]")
        w("        return _jnp.array([_jnp.interp(coord, grid, values)])")
        w("    return _interpolate")
        w("")
        w("def _init_resources(resource_data):")
        w("    _RESOURCES = {}")
        w("    if resource_data:")
        w("        for path, data in resource_data.items():")
        w("            _RESOURCES[path] = _build_interpolator(data)")
        w("    return _RESOURCES")
        w("")
