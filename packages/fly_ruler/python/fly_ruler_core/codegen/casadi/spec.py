"""CasADi 第二阶段编译的按目标划分的配置。

三个规格刻意不继承同一个 dataclass：native Python、独立 C++ 与 PX4 模块的有效
选项各不相同，拆成独立类型可以让非法组合无法构造，也不必存放用不到的可选字段。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal

from ...artifacts import ArtifactCachePolicy
from ...progress import CompilationVerbosity

type NativeBuildType = Literal["Debug", "Release", "RelWithDebInfo", "MinSizeRel"]


@dataclass(frozen=True)
class NativeCodegenSpec:
    """影响编译出的 pybind11 模块内容及其缓存键的选项。"""

    target: Literal["native_python"] = field(default="native_python", init=False)
    """固定目标标识，由类本身决定，不作为构造参数。"""
    batch_size: int = 1
    """批处理规模，决定标量还是批处理 wrapper ABI。"""
    num_threads: int | None = None
    """批处理循环的线程数；`None` 表示单线程。"""
    build_type: NativeBuildType = "Release"
    """CMake 构建类型。"""
    cache_policy: ArtifactCachePolicy = "reuse"
    """本阶段的 artifact 缓存策略。"""
    verbosity: CompilationVerbosity = "quiet"
    """编译报告的详细程度。"""
    color: bool = True
    """是否在编译报告里输出颜色。"""

    def __post_init__(self) -> None:
        """在构造 artifact 缓存键之前拒绝非法的 native ABI 选项。

        批大小决定生成 wrapper 的形状，线程数决定它的 OpenMP 执行策略，两者都是
        编译期取值，不承担运行时调参。字面量类型能在静态检查阶段拦住非法的缓存
        与构建取值，这里的检查为不带类型标注的调用方保留同样的保证。

        Raises:
            ValueError: `batch_size` 或 `num_threads` 小于 1，
                构建类型或缓存策略不在允许取值内。
            TypeError: `color` 不是 `bool`。
        """
        if self.batch_size < 1:
            raise ValueError("NativeCodegenSpec.batch_size must be at least 1.")
        if self.num_threads is not None and self.num_threads < 1:
            raise ValueError("NativeCodegenSpec.num_threads must be at least 1.")
        if self.build_type not in ("Debug", "Release", "RelWithDebInfo", "MinSizeRel"):
            raise ValueError(f"Unsupported native build type: {self.build_type!r}")
        if self.cache_policy not in ("reuse", "rebuild", "readonly", "off"):
            raise ValueError(f"Unsupported cache policy: {self.cache_policy!r}")
        if not isinstance(self.color, bool):
            raise TypeError("NativeCodegenSpec.color must be a bool.")


@dataclass(frozen=True)
class CppProjectCodegenSpec:
    """把模型导出为可移植、可编辑的 CMake 源码工程的配置。"""

    target: Literal["cpp_project"] = field(default="cpp_project", init=False)
    """固定目标标识，由类本身决定，不作为构造参数。"""
    output_dir: Path
    """用户可编辑工程副本的落地目录。"""
    project_name: str = "flyruler_model"
    """CMake 工程名。"""
    verbosity: CompilationVerbosity = "quiet"
    """生成报告的详细程度。"""
    color: bool = True
    """是否在报告里输出颜色。"""


@dataclass(frozen=True)
class Px4ModuleCodegenSpec:
    """把模型导出为 PX4 树外外部模块源码工程的配置。"""

    target: Literal["px4_module"] = field(default="px4_module", init=False)
    """固定目标标识，由类本身决定，不作为构造参数。"""
    output_dir: Path
    """用户可编辑工程副本的落地目录。"""
    project_name: str = "flyruler_model"
    """CMake 工程名。"""
    module_name: str = "flyruler_model"
    """PX4 模块名。"""
    verbosity: CompilationVerbosity = "quiet"
    """生成报告的详细程度。"""
    color: bool = True
    """是否在报告里输出颜色。"""


type CodegenSpec = NativeCodegenSpec | CppProjectCodegenSpec | Px4ModuleCodegenSpec


__all__ = [
    "NativeCodegenSpec",
    "CppProjectCodegenSpec",
    "Px4ModuleCodegenSpec",
    "CodegenSpec",
    "NativeBuildType",
]
