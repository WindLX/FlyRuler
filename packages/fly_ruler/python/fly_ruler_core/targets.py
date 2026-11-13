"""目标请求：选择生成形态、资源部署和本机构建设置，不持有运行实例。"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Literal, TypeVar

from .backends import Backend

__all__ = [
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

type DenormalMode = Literal["inherit", "flush_to_zero"]
"""subnormal执行策略：继承线程环境，或在支持的目标上作用域内清零。"""


def _validate_denormal_mode(mode: DenormalMode) -> None:
    """拒绝未声明的 subnormal 策略，避免生成与运行采用不同浮点约定。"""
    if mode not in ("inherit", "flush_to_zero"):
        raise ValueError(f"Unsupported denormal mode: {mode!r}")


ArrayT = TypeVar("ArrayT")


NameT = TypeVar("NameT", Literal["numpy"], Literal["jax"], Literal["casadi"])


@dataclass(frozen=True)
class _BuiltinTarget[NameT]:
    """仅以固定名称标识内置 Python 生成目标，不持有生成或执行实例。"""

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
class NativeBuildOptions:
    """Native构建内容契约；调度与输出由OperationContext控制。"""

    generator: str | None = None
    """CMake 生成器，例如 Ninja 或 Unix Makefiles。"""
    cmake_defines: Mapping[str, str] = field(default_factory=dict)
    """CMake 配置变量；编译器与 flags 等设置参与 native 缓存键。"""

    def __post_init__(self) -> None:
        """检查生成器、CMake 变量名与库自有变量冲突，并快照配置映射。"""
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
        """按生成器和排序后的变量内容计算哈希，不依赖字典插入顺序。"""
        return hash(
            (
                self.generator,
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
        """校验标量原生目标的浮点策略、资源部署方式与 CMake 构建类型。"""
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
        """额外验证固定批大小和线程数，再校验原生资源、构建与浮点设置。"""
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
        """验证源码工程的资源部署方式和线程浮点策略，不在构造时执行构建。"""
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
        """核对 PX4 资源部署方式；当前目标只接受继承浮点环境的策略。"""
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
