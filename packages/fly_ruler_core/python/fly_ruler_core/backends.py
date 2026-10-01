"""Public backend objects used by the compiler and compiled models."""

from __future__ import annotations

from importlib.util import find_spec
from typing import TYPE_CHECKING, Any, cast

from .backend_spec import Backend, BackendGenerator, MissingBackend, RuntimeOps

if TYPE_CHECKING:
    from .runtime.backend import CasadiArray, JaxArray, NumpyArray
else:
    type NumpyArray = Any
    type JaxArray = Any
    type CasadiArray = Any


def _numpy_codegen() -> BackendGenerator[NumpyArray]:
    from .codegen.python import PythonBackend, PythonModuleGenerator

    return PythonModuleGenerator[NumpyArray](PythonBackend.NUMPY)


def _jax_codegen() -> BackendGenerator[JaxArray]:
    from .codegen.python import PythonBackend, PythonModuleGenerator

    return PythonModuleGenerator[JaxArray](PythonBackend.JAX)


def _casadi_codegen() -> BackendGenerator[CasadiArray]:
    from .codegen.python import PythonBackend, PythonModuleGenerator

    return PythonModuleGenerator[CasadiArray](PythonBackend.CASADI)


def _numpy_runtime() -> type[RuntimeOps[NumpyArray]]:
    from .runtime.backend import NumPyRuntime

    return NumPyRuntime


def _jax_runtime() -> type[RuntimeOps[JaxArray]]:
    from .runtime.backend import JAXRuntime

    return JAXRuntime


def _casadi_runtime() -> type[RuntimeOps[CasadiArray]]:
    from .runtime.backend import CasADiRuntime

    return CasADiRuntime


_HAS_JAX = find_spec("jax") is not None
_HAS_CASADI = find_spec("casadi") is not None

numpy: Backend[NumpyArray] = Backend("numpy", _numpy_codegen, _numpy_runtime)

jax: Backend[JaxArray] = (
    Backend("jax", _jax_codegen, _jax_runtime)
    if _HAS_JAX
    else cast(Backend[JaxArray], MissingBackend[JaxArray]("jax"))
)

casadi: Backend[CasadiArray] = (
    Backend("casadi", _casadi_codegen, _casadi_runtime)
    if _HAS_CASADI
    else cast(Backend[CasadiArray], MissingBackend[CasadiArray]("casadi"))
)

__all__ = ["Backend", "RuntimeOps", "casadi", "jax", "numpy"]
