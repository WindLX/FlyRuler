from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypeVar

from .backend_spec import Backend

ArrayT = TypeVar("ArrayT")


NameT = TypeVar("NameT", Literal["numpy"], Literal["jax"], Literal["casadi"])


@dataclass(frozen=True)
class _BuiltinTarget[NameT]:
    name: NameT


@dataclass(frozen=True)
class PythonTarget[ArrayT]:
    """使用已注册 Python backend 的编译目标。

    Args:
        backend: 提供代码生成与运行时数组操作的 backend。
    """

    backend: Backend[ArrayT]
    """提供代码生成与运行时数组操作的 backend。"""


@dataclass(frozen=True)
class TorchTarget:
    """生成可反向传播的 PyTorch 模型，设备和精度仅作用于该模型。

    Args:
        device: PyTorch 设备，例如 `"cpu"`、`"cuda"` 或 `"cuda:1"`。
        dtype: 计算精度，默认 `"float32"`，也可使用 `"float64"`。
    """

    device: str = "cpu"
    """该模型的张量设备。"""
    dtype: Literal["float32", "float64"] = "float32"
    """该模型的计算精度。"""

    def __post_init__(self) -> None:
        if self.dtype not in ("float32", "float64"):
            raise ValueError("TorchTarget.dtype must be 'float32' or 'float64'.")


@dataclass(frozen=True)
class NativeTarget:
    """编译生成的标量 native Python 扩展。

    Args:
        build_type: CMake 构建类型，默认为 `"Release"`。
    """

    build_type: Literal["Debug", "Release", "RelWithDebInfo", "MinSizeRel"] = "Release"
    """CMake 构建类型。"""

    def __post_init__(self) -> None:
        if self.build_type not in ("Debug", "Release", "RelWithDebInfo", "MinSizeRel"):
            raise ValueError(f"Unsupported native build type: {self.build_type!r}")


@dataclass(frozen=True)
class NativeBatchTarget:
    """编译支持固定批量维度的 native Python 扩展。

    Args:
        batch_size: 每次调用处理的模型实例数，必须大于零。
        num_threads: OpenMP 工作线程数；`None` 使用构建器的默认值。
        build_type: CMake 构建类型，默认为 `"Release"`。
    """

    batch_size: int
    """每次调用处理的模型实例数。"""
    num_threads: int | None = None
    """OpenMP 工作线程数；`None` 使用构建器的默认值。"""
    build_type: Literal["Debug", "Release", "RelWithDebInfo", "MinSizeRel"] = "Release"
    """CMake 构建类型。"""

    def __post_init__(self) -> None:
        if self.batch_size < 1:
            raise ValueError("NativeBatchTarget.batch_size must be at least 1.")
        if self.num_threads is not None and self.num_threads < 1:
            raise ValueError("NativeBatchTarget.num_threads must be at least 1.")
        if self.build_type not in ("Debug", "Release", "RelWithDebInfo", "MinSizeRel"):
            raise ValueError(f"Unsupported native build type: {self.build_type!r}")


@dataclass(frozen=True)
class CppTarget:
    """生成可独立构建的 C++ 工程。

    Args:
        project_name: 生成工程使用的项目名，默认为 `"flyruler_model"`。
    """

    project_name: str = "flyruler_model"
    """生成工程使用的项目名。"""


@dataclass(frozen=True)
class Px4Target:
    """生成 PX4 模块工程。

    Args:
        project_name: 工程目录名称，默认为 `"flyruler_model"`。
        module_name: PX4 模块标识，默认为 `"flyruler_model"`。
    """

    project_name: str = "flyruler_model"
    """工程目录名称。"""
    module_name: str = "flyruler_model"
    """PX4 模块标识。"""


numpy: _BuiltinTarget[Literal["numpy"]] = _BuiltinTarget("numpy")
"""使用 NumPy 后端编译 Python 模型的目标。"""
jax: _BuiltinTarget[Literal["jax"]] = _BuiltinTarget("jax")
"""使用 JAX 后端编译 Python 模型的目标。"""
casadi: _BuiltinTarget[Literal["casadi"]] = _BuiltinTarget("casadi")
"""使用 CasADi 后端编译 Python 模型的目标。"""

torch = TorchTarget()
"""使用 CPU、float32 的 PyTorch 目标；需要安装 torch extra。"""

__all__ = [
    "torch",
    "TorchTarget",
    "numpy",
    "jax",
    "casadi",
    "PythonTarget",
    "NativeTarget",
    "NativeBatchTarget",
    "CppTarget",
    "Px4Target",
]
