"""NumPy backend for FlyRuler CodeGen.

Generates pure-Python source code that uses NumPy operations.
The generated code is a self-contained module with zero tree-walking
overhead — all expressions are inlined as native Python arithmetic
and ``np.*`` calls.

Structural code generation (unpack/pack, block functions, system-level
orchestration) is inherited from ``StructuralCodeGen``.
"""

from __future__ import annotations

from typing import Any

import numpy as np

from .numpy_like_expr_lower import NumPyLikeExpressionLowerer
from .structural_codegen import PythonModuleCodeGen


class NumPyCodeGen(NumPyLikeExpressionLowerer, PythonModuleCodeGen):
    """Code generator targeting NumPy.

    Usage::

        gen = NumPyCodeGen()
        module = gen.generate(plan, resource_map=...)
        model = CompiledModel(module, plan, backend=backends.numpy)
        xdot, y, effects = model.continuous_fn(t, x0, xd0, u0, p0)
    """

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
        if isinstance(value, np.ndarray):
            return self._list_to_np(value.tolist())
        return f"np.array({value!r})"

    def _list_to_np(self, lst: list[Any]) -> str:
        """Convert a nested Python list to np.array(...) code."""
        if not lst:
            return "np.array([])"
        flat = self._flatten_list(lst, 0)
        return f"np.array({flat})"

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
    # the resource_init.jinja2 template.  The default property values
    # (_resource_init_backend_type="numpy", _resource_init_backend_module="numpy",
    # _resource_init_local_alias="_np") match NumPy exactly.
