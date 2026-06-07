"""FlyRuler CodeGen — code generation backends.

Generates pure Python source code from a ``PyCompiledPlan``, eliminating
runtime AST interpretation overhead.

Architecture
------------
- ``CodeGenBackend`` (ABC) — abstract interface for all backends
- ``StructuralCodeGen`` — template-method base with shared module structure
  (unpack/pack, block functions, system-level orchestration). Backends
  only need to implement expression lowering and a few hooks.
- ``NumPyCodeGen`` — NumPy backend (~250 lines of backend-specific code)
- ``CompiledModule`` / ``CompiledModel`` — output containers

Usage::

    from fly_ruler_core.codegen import NumPyCodeGen, CompiledModel
    from fly_ruler_core.core.runtime import NumPyBackend

    gen = NumPyCodeGen()
    module = gen.generate(plan, resource_map=...)
    model = CompiledModel(module, plan, backend=NumPyBackend)
    xdot, xd_next, y, effects = model.continuous_fn(t, x0, xd0, u0, p0)
"""

from .backend import CodeGenBackend
from .casadi_backend import CasADiCodeGen
from .jax_backend import JAXCodeGen
from .models import CompiledModel, CompiledModule
from .numpy_backend import NumPyCodeGen
from .structural_codegen import StructuralCodeGen

__all__ = [
    "CasADiCodeGen",
    "CodeGenBackend",
    "CompiledModel",
    "CompiledModule",
    "JAXCodeGen",
    "NumPyCodeGen",
    "StructuralCodeGen",
]
