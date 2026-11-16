"""可恢复源码工程的确定描述与模型、文件闭包组合。"""

from __future__ import annotations

import shlex
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal

from fly_ruler_core.model.program import ModelProgram

from .generation import BlockRepresentation
from .optimization import OptimizationReport
from .target import EntryContract
from .types import Artifact

if TYPE_CHECKING:
    from fly_ruler_core.operation import CompilationReport

__all__ = ["SourceProject", "ProjectDescription"]

_SOURCE_PROJECT_VERSION = 1


@dataclass(frozen=True)
class ProjectDescription:
    """工程生成时固定的构建要求和执行事实，不包含导出机的运行 ABI。"""

    kind: Literal["cpp_project", "px4_module"]
    """独立 C++ 工程或 PX4 外部模块。"""
    name: str
    """生成器实际采用的规范工程名。"""
    library_target: str
    """CMake 实际库目标名；PX4 为 modules__<module_name>。"""
    module_name: str | None
    """PX4 实际模块名；独立 C++ 工程为 None。"""
    build_system: Literal["cmake", "px4"]
    """构建入口；读取工程不会启动构建。"""
    cmake_minimum: str | None
    """工程要求的最低 CMake 版本；None 表示由 PX4 checkout 决定。"""
    cxx_standard: int
    """生成 C++ 包装的语言版本。"""
    resource_mode: Literal["external_npz", "embedded"]
    """固定资源的外置或链接部署方式。"""
    denormal_mode: Literal["inherit", "flush_to_zero"]
    """数值入口实际使用的线程浮点策略。"""
    resource_abi_version: int
    """固定资源 ABI；没有资源时为零。"""
    generator_version: str
    """执行工程生成的 fly-ruler 发行版本。"""
    casadi_version: str
    """生成 C 源码所用的 CasADi 版本。"""
    source_target_key: str | None
    """复用保存图时的来源目标身份；直接从模型生成时为 None。"""
    entries: Mapping[str, EntryContract]
    """生成器实际交付的五类入口声明。"""
    optimization: OptimizationReport
    """生成时固定的依赖裁切结果。"""
    block_decisions: tuple[BlockRepresentation, ...]
    """实际 Block 表示及选择依据，不包含操作耗时。"""

    def __post_init__(self) -> None:
        """固定执行契约映射，核对工程形态与实际构建入口一致。"""
        object.__setattr__(self, "entries", MappingProxyType(dict(self.entries)))
        if self.kind == "cpp_project":
            if self.build_system != "cmake" or self.module_name is not None:
                raise ValueError("C++ project requires CMake and no PX4 module")
            if self.library_target != self.name:
                raise ValueError("C++ project library target must match project name")
        elif (
            self.build_system != "px4"
            or not self.module_name
            or self.library_target != f"modules__{self.module_name}"
        ):
            raise ValueError("PX4 project requires its named external module")
        if self.cxx_standard != 17 or self.resource_abi_version not in (0, 1):
            raise ValueError("Unsupported project language or resource ABI")


@dataclass(frozen=True)
class SourceProject:
    """组合来源模型、确定工程描述和保持原目录结构的文件闭包。"""

    program: ModelProgram
    """由工程自身闭包恢复的模型；资产不依赖原生成缓存。"""
    description: ProjectDescription
    """有效构建、执行与生成事实。"""
    artifact: Artifact
    """校验通过的完整源码工程文件闭包。"""
    compilation_report: CompilationReport | None = None
    """本次导出操作的报告；从路径恢复时为 None。"""

    @property
    def output_dir(self) -> Path:
        """返回当前工程根目录；不另存生成时的绝对路径。"""
        return self.artifact.path

    @property
    def target(self) -> Literal["cpp_project", "px4_module"]:
        """返回实际源码工程类别。"""
        return self.description.kind

    @property
    def build_hint(self) -> str:
        """按当前位置给出构建命令；PX4 命令在其 checkout 中执行。"""
        if self.description.kind == "cpp_project":
            return "cmake -S . -B build && cmake --build build"
        return "make px4_sitl EXTERNAL_MODULES_LOCATION=" + shlex.quote(
            str(self.output_dir)
        )
