"""提供内置生成后端和文件草稿扩展协议。"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from fly_ruler_core.codegen.protocols import BackendGenerator
    from fly_ruler_core.runtime.backend import CasadiDMArray, JaxArray, NumpyArray
    from fly_ruler_core.runtime.protocols import BackendRuntime

__all__ = [
    "Backend",
    "casadi",
    "jax",
    "numpy",
]


@dataclass(frozen=True)
class Backend[ArrayT]:
    """将生成器工厂与同名的执行提供者工厂配对。

    Args:
        name: 参与目标身份的稳定名称；执行提供者必须使用同一名称。
        codegen_factory: 为一次生成操作创建文件生成器，不创建运行实例。
        runtime_factory: 提供已有目标的绑定能力；各次绑定独立拥有运行资源。
        options: 影响数值实现的字符串选项，构造时复制并固定为只读映射。
    """

    name: str
    """参与目标身份的稳定后端名称。"""
    codegen_factory: Callable[[], BackendGenerator]
    """创建只写生成文件的新生成器。"""
    runtime_factory: Callable[[], BackendRuntime[ArrayT]]
    """取得可独立使用的执行提供者。"""
    options: Mapping[str, str] = field(default_factory=dict)
    """后端数值选项；绑定时须与保存目标一致。"""

    def __post_init__(self) -> None:
        """复制数值选项并固定所有权，防止调用者修改已建立的后端身份。"""
        object.__setattr__(self, "options", MappingProxyType(dict(self.options)))

    def create_codegen(self) -> BackendGenerator:
        """创建新的文件生成器。

        Returns:
            实现文件生成协议的后端生成器。
        """
        return self.codegen_factory()


def _numpy_codegen() -> BackendGenerator:
    """为一次生成操作创建 NumPy 源码生成器，实际 lowering 仅在调用工厂后装载。"""
    from fly_ruler_core.codegen.python.generator import _PythonModuleGenerator

    return _PythonModuleGenerator("numpy")


def _jax_codegen() -> BackendGenerator:
    """为一次生成操作创建 JAX 源码生成器，不在后端描述导入时装载 JAX。"""
    from fly_ruler_core.codegen.python.generator import _PythonModuleGenerator

    return _PythonModuleGenerator("jax")


def _casadi_codegen() -> BackendGenerator:
    """为一次生成操作创建 CasADi 图生成器，不创建数值执行实例。"""
    from fly_ruler_core.codegen.python.generator import _PythonModuleGenerator

    return _PythonModuleGenerator("casadi")


def _numpy_runtime() -> BackendRuntime[NumpyArray]:
    """取得 NumPy 执行提供者；每次 bind 独立拥有实际运行资源。"""
    from fly_ruler_core.runtime.providers import numpy

    return numpy


def _jax_runtime() -> BackendRuntime[JaxArray]:
    """取得 JAX 执行提供者，不在声明或轻量产物读取时初始化后端。"""
    from fly_ruler_core.runtime.providers import jax

    return jax


def _casadi_runtime() -> BackendRuntime[CasadiDMArray]:
    """取得 CasADi 执行提供者，绑定时读取既有图而不重新生成。"""
    from fly_ruler_core.runtime.providers import casadi

    return casadi


numpy: Backend[NumpyArray] = Backend("numpy", _numpy_codegen, _numpy_runtime)
"""生成 NumPy 数组方言的 Python 源码。"""
jax: Backend[JaxArray] = Backend("jax", _jax_codegen, _jax_runtime)
"""生成 JAX 数组方言的 Python 源码。"""
casadi: Backend[CasadiDMArray] = Backend("casadi", _casadi_codegen, _casadi_runtime)
"""使用 CasADi 方言构建可保存的符号图。"""
