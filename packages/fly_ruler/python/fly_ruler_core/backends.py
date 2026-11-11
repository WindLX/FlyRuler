"""提供内置生成后端和文件草稿扩展协议。"""

from __future__ import annotations

from typing import TYPE_CHECKING

from fly_ruler_core.artifacts.types import ArtifactDraft
from fly_ruler_core.backend_spec import (
    Backend,
    BackendGenerator,
    BackendRuntime,
    RuntimeOps,
)

if TYPE_CHECKING:
    from fly_ruler_core.runtime.backend import CasadiDMArray, JaxArray, NumpyArray


def _numpy_codegen() -> BackendGenerator:
    from fly_ruler_core.codegen.python.generator import _PythonModuleGenerator

    return _PythonModuleGenerator("numpy")


def _jax_codegen() -> BackendGenerator:
    from fly_ruler_core.codegen.python.generator import _PythonModuleGenerator

    return _PythonModuleGenerator("jax")


def _casadi_codegen() -> BackendGenerator:
    from fly_ruler_core.codegen.python.generator import _PythonModuleGenerator

    return _PythonModuleGenerator("casadi")


def _numpy_runtime() -> BackendRuntime[NumpyArray]:
    from fly_ruler_core.runtime.providers import numpy

    return numpy


def _jax_runtime() -> BackendRuntime[JaxArray]:
    from fly_ruler_core.runtime.providers import jax

    return jax


def _casadi_runtime() -> BackendRuntime[CasadiDMArray]:
    from fly_ruler_core.runtime.providers import casadi

    return casadi


numpy: Backend[NumpyArray] = Backend("numpy", _numpy_codegen, _numpy_runtime)
"""生成 NumPy 数组方言的 Python 源码。"""
jax: Backend[JaxArray] = Backend("jax", _jax_codegen, _jax_runtime)
"""生成 JAX 数组方言的 Python 源码。"""
casadi: Backend[CasadiDMArray] = Backend("casadi", _casadi_codegen, _casadi_runtime)
"""使用 CasADi 方言构建可保存的符号图。"""

__all__ = [
    "ArtifactDraft",
    "Backend",
    "BackendGenerator",
    "BackendRuntime",
    "RuntimeOps",
    "casadi",
    "jax",
    "numpy",
]
