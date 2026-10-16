from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Literal, TypeVar

from .backend_spec import Backend

type DenormalMode = Literal["inherit", "flush_to_zero"]
"""subnormal执行策略：继承线程环境，或在支持的目标上作用域内清零。"""


def _validate_denormal_mode(mode: DenormalMode) -> None:
    if mode not in ("inherit", "flush_to_zero"):
        raise ValueError(f"Unsupported denormal mode: {mode!r}")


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
class NativeBuildOptions:
    """控制 native 的 CMake 配置与构建。

    Args:
        parallel_jobs: 构建并发数；None 沿用 CMake 环境或默认值。
        generator: CMake 生成器；None 沿用环境或 CMake 默认值。
        verbose: 是否记录实际编译和链接命令，默认 False。
        stream_output: 是否将 CMake 合并输出逐行同步到 stdout，默认 True；仍保存日志。
        cmake_defines: CMake 变量名到字符串值的映射，逐项传为 `-D` 参数。
            可设置编译器、flags、LTO 与 toolchain 文件；构建类型由 target 控制。

    Note:
        generator 与 cmake_defines 参与 native 缓存身份；parallel_jobs、verbose
        与 stream_output 只控制构建执行，不改变产物内容身份。
        构建并发不作用于 Python 模型分析。
    """

    parallel_jobs: int | None = None
    """CMake 构建并发数；不影响模型分析或批量运行线程数。"""
    generator: str | None = None
    """CMake 生成器，例如 Ninja 或 Unix Makefiles。"""
    verbose: bool = False
    """在构建日志中记录实际编译与链接命令。"""
    cmake_defines: Mapping[str, str] = field(default_factory=dict)
    """CMake 配置变量；编译器与 flags 等设置参与 native 缓存键。"""
    stream_output: bool = True
    """逐行同步 CMake stdout/stderr 到 stdout，同时保存完整日志。"""

    def __post_init__(self) -> None:
        if self.parallel_jobs is not None and self.parallel_jobs < 1:
            raise ValueError("NativeBuildOptions.parallel_jobs must be at least 1.")
        if self.generator is not None and not self.generator.strip():
            raise ValueError("NativeBuildOptions.generator must not be empty.")
        reserved = {"CMAKE_BUILD_TYPE", "CMAKE_GENERATOR", "Python_EXECUTABLE"}
        for key in self.cmake_defines:
            if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", key) is None:
                raise ValueError(f"Invalid CMake variable name: {key!r}")
            if key in reserved:
                raise ValueError(f"CMake variable {key!r} is managed by FlyRuler.")
        object.__setattr__(
            self, "cmake_defines", MappingProxyType(dict(self.cmake_defines))
        )

    def __hash__(self) -> int:
        return hash(
            (
                self.parallel_jobs,
                self.generator,
                self.verbose,
                self.stream_output,
                tuple(sorted(self.cmake_defines.items())),
            )
        )


@dataclass(frozen=True)
class NativeTarget:
    """编译生成的标量 native Python 扩展。

    Args:
        build_type: CMake 构建类型，默认为 `"Release"`。
        build: CMake 配置与构建选项，默认沿用本机环境。
        denormal_mode: inherit保留执行线程环境；flush_to_zero临时启用FTZ/DAZ。
        resource_mode: external_npz 由 C++ 初始化加载；embedded 只读链接。
    """

    build_type: Literal["Debug", "Release", "RelWithDebInfo", "MinSizeRel"] = "Release"
    """CMake 构建类型。"""
    build: NativeBuildOptions = field(default_factory=NativeBuildOptions)
    """CMake 配置与构建选项。"""
    resource_mode: Literal["external_npz", "embedded"] = "external_npz"
    """固定只读资源的部署方式。"""

    denormal_mode: DenormalMode = "inherit"
    """subnormal算术策略；不改变模型表达式，不影响其他backend。"""

    def __post_init__(self) -> None:
        _validate_denormal_mode(self.denormal_mode)
        if self.resource_mode not in ("external_npz", "embedded"):
            raise ValueError(
                f"Unsupported native resource mode: {self.resource_mode!r}"
            )
        if self.build_type not in ("Debug", "Release", "RelWithDebInfo", "MinSizeRel"):
            raise ValueError(f"Unsupported native build type: {self.build_type!r}")


@dataclass(frozen=True)
class NativeBatchTarget:
    """编译支持固定批量维度的 native Python 扩展。

    Args:
        batch_size: 每次调用处理的模型实例数，必须大于零。
        num_threads: OpenMP 工作线程数；`None` 使用构建器的默认值。
        build_type: CMake 构建类型，默认为 `"Release"`。
        build: CMake 配置与构建选项，默认沿用本机环境。
        denormal_mode: inherit保留执行线程环境；flush_to_zero临时启用FTZ/DAZ。
        resource_mode: external_npz 由 C++ 初始化加载；embedded 只读链接。
    """

    batch_size: int
    """每次调用处理的模型实例数。"""
    num_threads: int | None = None
    """OpenMP 工作线程数；`None` 使用构建器的默认值。"""
    build_type: Literal["Debug", "Release", "RelWithDebInfo", "MinSizeRel"] = "Release"
    """CMake 构建类型。"""
    build: NativeBuildOptions = field(default_factory=NativeBuildOptions)
    """CMake 配置与构建选项。"""
    resource_mode: Literal["external_npz", "embedded"] = "external_npz"
    """固定只读资源的部署方式；batch共享不可变资源。"""

    denormal_mode: DenormalMode = "inherit"
    """subnormal算术策略；不改变模型表达式，不影响其他backend。"""

    def __post_init__(self) -> None:
        _validate_denormal_mode(self.denormal_mode)
        if self.resource_mode not in ("external_npz", "embedded"):
            raise ValueError(
                f"Unsupported native resource mode: {self.resource_mode!r}"
            )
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
        denormal_mode: inherit保留执行线程环境；flush_to_zero临时启用FTZ/DAZ。
        resource_mode: external_npz（默认）或 embedded，数学与公开调用相同。
    """

    project_name: str = "flyruler_model"
    """生成工程使用的项目名。"""
    resource_mode: Literal["external_npz", "embedded"] = "external_npz"
    """固定只读资源的部署方式。"""

    denormal_mode: DenormalMode = "inherit"
    """subnormal算术策略；不改变模型表达式，不影响其他backend。"""

    def __post_init__(self) -> None:
        _validate_denormal_mode(self.denormal_mode)
        if self.resource_mode not in ("external_npz", "embedded"):
            raise ValueError(f"Unsupported C++ resource mode: {self.resource_mode!r}")


@dataclass(frozen=True)
class Px4Target:
    """生成 PX4 模块工程。

    Args:
        project_name: 工程目录名称，默认为 `"flyruler_model"`。
        module_name: PX4 模块标识，默认为 `"flyruler_model"`。
        denormal_mode: 当前只支持inherit，保留执行线程浮点环境。
        resource_mode: 默认 embedded；external_npz 需要文件系统及加载依赖。
    """

    project_name: str = "flyruler_model"
    """工程目录名称。"""
    module_name: str = "flyruler_model"
    """PX4 模块标识。"""
    resource_mode: Literal["external_npz", "embedded"] = "embedded"
    """默认直接链接固定资源；外置模式需目标文件系统支持。"""

    denormal_mode: DenormalMode = "inherit"
    """PX4当前只接受inherit，不修改执行线程的浮点环境。"""

    def __post_init__(self) -> None:
        _validate_denormal_mode(self.denormal_mode)
        if self.denormal_mode != "inherit":
            raise ValueError("PX4 currently supports only denormal_mode='inherit'.")
        if self.resource_mode not in ("external_npz", "embedded"):
            raise ValueError(f"Unsupported PX4 resource mode: {self.resource_mode!r}")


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
    "NativeBuildOptions",
    "DenormalMode",
    "NativeTarget",
    "NativeBatchTarget",
    "CppTarget",
    "Px4Target",
]
