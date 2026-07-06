"""FlyRuler CodeGen — code generation backends.

Generates pure Python source code from a ``PyCompiledPlan``, eliminating
runtime AST interpretation overhead.

Architecture
------------
- ``CodeGenBackend`` (ABC) — abstract interface for all backends
- ``PythonModuleCodeGen`` — template-method base with shared module structure
  (unpack/pack, block functions, system-level orchestration). Backends
  only need to implement expression lowering and a few hooks.
- ``NumPyCodeGen`` — NumPy backend (~250 lines of backend-specific code)
- ``GeneratedModule`` — output container (artifacts.py)

Usage::

    from fly_ruler_core.codegen import NumPyCodeGen
    from fly_ruler_core import backends
    from fly_ruler_core.runtime import CompiledModel

    gen = NumPyCodeGen()
    module = gen.generate(plan, resource_map=...)
    model = CompiledModel(module, plan, backend=backends.numpy)
    xdot, xd_next, y, effects = model.continuous_fn(t, x0, xd0, u0, p0)
"""

from typing import Any

from ..artifacts import GeneratedModule
from .backend import CodeGenBackend
from .structural_codegen import PythonModuleCodeGen, StructuralCodeGen


def __getattr__(name: str) -> Any:
    if name == "NumPyCodeGen":
        from .numpy_backend import NumPyCodeGen

        return NumPyCodeGen
    if name == "JAXCodeGen":
        from .jax_backend import JAXCodeGen

        return JAXCodeGen
    if name == "CasADiCodeGen":
        from .casadi_backend import CasADiCodeGen

        return CasADiCodeGen
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "CasADiCodeGen",
    "CodeGenBackend",
    "GeneratedModule",
    "JAXCodeGen",
    "NumPyCodeGen",
    "PythonModuleCodeGen",
    "StructuralCodeGen",
]
