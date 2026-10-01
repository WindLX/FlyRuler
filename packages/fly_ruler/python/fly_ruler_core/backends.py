"""编译器与编译模型使用的公开后端对象。"""

from __future__ import annotations

from importlib.util import find_spec
from typing import TYPE_CHECKING, Any, cast

from .backend_spec import Backend, BackendGenerator, MissingBackend, RuntimeOps

if TYPE_CHECKING:
    from .runtime.backend import CasadiArray, JaxArray, NumpyArray
else:
    type NumpyArray = Any
    """NumPy 数组的类型别名。"""
    type JaxArray = Any
    """JAX 数组的类型别名。"""
    type CasadiArray = Any
    """CasADi 数组的类型别名。"""


def _numpy_codegen() -> BackendGenerator[NumpyArray]:
    from .codegen.python.generator import _PythonBackend, _PythonModuleGenerator

    return _PythonModuleGenerator[NumpyArray](_PythonBackend.NUMPY)


def _jax_codegen() -> BackendGenerator[JaxArray]:
    from .codegen.python.generator import _PythonBackend, _PythonModuleGenerator

    return _PythonModuleGenerator[JaxArray](_PythonBackend.JAX)


def _casadi_codegen() -> BackendGenerator[CasadiArray]:
    from .codegen.python.generator import _PythonBackend, _PythonModuleGenerator

    return _PythonModuleGenerator[CasadiArray](_PythonBackend.CASADI)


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
"""始终可用的 NumPy 后端。"""

jax: Backend[JaxArray] = (
    Backend("jax", _jax_codegen, _jax_runtime)
    if _HAS_JAX
    else cast(Backend[JaxArray], MissingBackend[JaxArray]("jax"))
)
"""JAX 后端；未安装 jax 时为提示安装的占位对象。"""

casadi: Backend[CasadiArray] = (
    Backend("casadi", _casadi_codegen, _casadi_runtime)
    if _HAS_CASADI
    else cast(Backend[CasadiArray], MissingBackend[CasadiArray]("casadi"))
)
"""CasADi 后端；未安装 casadi 时为提示安装的占位对象。"""

__all__ = ["Backend", "RuntimeOps", "casadi", "jax", "numpy"]
