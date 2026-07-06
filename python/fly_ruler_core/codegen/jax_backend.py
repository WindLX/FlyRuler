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
from typing import Any

from .numpy_like_expr_lower import NumPyLikeExpressionLowerer
from .structural_codegen import PythonModuleCodeGen

_EM = Callable[[str], None]


class JAXCodeGen(NumPyLikeExpressionLowerer, PythonModuleCodeGen):
    """Code generator targeting JAX (jax.numpy).

    Usage::

        gen = JAXCodeGen()
        module = gen.generate(plan, resource_map=...)
        model = CompiledModel(module, plan, backend=backends.jax)

        # The generated continuous_fn accepts/takes jax.Array
        xdot, xd_next, y, effects = model.continuous_fn(t, x0, xd0, u0, p0)
    """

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
            return self._list_to_jnp(value.tolist())  # type: ignore
        return f"{self._alias}.array({value!r})"

    def _list_to_jnp(self, lst: list[Any]) -> str:
        """Convert a nested Python list to jnp.array(...) code."""
        if not lst:
            return f"{self._alias}.array([])"
        flat = self._flatten_list(lst, 0)
        return f"{self._alias}.array({flat})"

    def _flatten_list(self, lst: Any, depth: int) -> str:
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
