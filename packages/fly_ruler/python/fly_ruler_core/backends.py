"""编译器与编译模型使用的公开后端对象。"""

from __future__ import annotations

from typing import TYPE_CHECKING

from .backend_spec import Backend, BackendGenerator, RuntimeOps
from .casadi_options import CasadiOptions

if TYPE_CHECKING:
    from .runtime.backend import CasadiDMArray, JaxArray, NumpyArray, TorchArray


def _numpy_codegen() -> BackendGenerator[NumpyArray]:
    from .codegen.python.generator import _PythonBackend, _PythonModuleGenerator

    generator: _PythonModuleGenerator[NumpyArray] = _PythonModuleGenerator(
        _PythonBackend.NUMPY
    )
    return generator


def _jax_codegen() -> BackendGenerator[JaxArray]:
    from .codegen.python.generator import _PythonBackend, _PythonModuleGenerator

    generator: _PythonModuleGenerator[JaxArray] = _PythonModuleGenerator(
        _PythonBackend.JAX
    )
    return generator


def _casadi_codegen() -> BackendGenerator[CasadiDMArray]:
    from .codegen.python.generator import _PythonBackend, _PythonModuleGenerator

    generator: _PythonModuleGenerator[CasadiDMArray] = _PythonModuleGenerator(
        _PythonBackend.CASADI
    )
    return generator


def _configured_casadi(
    options: CasadiOptions, block_paths: tuple[str, ...]
) -> Backend[CasadiDMArray]:
    from .codegen.python.generator import _PythonModuleGenerator

    def codegen() -> BackendGenerator[CasadiDMArray]:
        return _PythonModuleGenerator("casadi", casadi=options, block_paths=block_paths)

    return Backend("casadi", codegen, _casadi_runtime)


def _numpy_runtime() -> type[RuntimeOps[NumpyArray]]:
    from .runtime.backend import NumPyRuntime

    return NumPyRuntime


def _jax_runtime() -> type[RuntimeOps[JaxArray]]:
    from .runtime.backend import JAXRuntime

    return JAXRuntime


def _casadi_runtime() -> type[RuntimeOps[CasadiDMArray]]:
    from .runtime.backend import CasADiDMRuntime

    return CasADiDMRuntime


numpy: Backend[NumpyArray] = Backend("numpy", _numpy_codegen, _numpy_runtime)
"""始终可用的 NumPy 后端。"""

jax: Backend[JaxArray] = Backend("jax", _jax_codegen, _jax_runtime)
"""JAX 后端；未安装 jax 时为提示安装的占位对象。"""

casadi: Backend[CasadiDMArray] = Backend("casadi", _casadi_codegen, _casadi_runtime)
"""CasADi 后端；未安装 casadi 时为提示安装的占位对象。"""


def _configured_torch(
    device: str = "cpu", dtype: str = "float32"
) -> Backend[TorchArray]:
    from .codegen.python.generator import _PythonBackend, _PythonModuleGenerator
    from .runtime.torch import configured_torch_runtime

    def codegen() -> BackendGenerator[TorchArray]:
        return _PythonModuleGenerator(_PythonBackend.TORCH, device=device, dtype=dtype)

    def runtime() -> type[RuntimeOps[TorchArray]]:
        return configured_torch_runtime(device, dtype)

    return Backend(
        "torch", codegen, runtime, options={"device": device, "dtype": dtype}
    )


def _torch_codegen() -> BackendGenerator[TorchArray]:
    return _configured_torch().create_codegen()


def _torch_runtime() -> type[RuntimeOps[TorchArray]]:
    return _configured_torch().runtime_factory()


torch: Backend[TorchArray] = Backend(
    "torch",
    _torch_codegen,
    _torch_runtime,
    options={"device": "cpu", "dtype": "float32"},
)
"""可选 PyTorch 后端，默认使用 CPU、float32。"""

__all__ = ["Backend", "RuntimeOps", "casadi", "jax", "numpy", "torch"]
