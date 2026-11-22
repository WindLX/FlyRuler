"""可恢复源码工程的确定描述与模型、文件闭包组合。"""

from __future__ import annotations

import shlex
from collections.abc import Mapping
from dataclasses import asdict, dataclass
from pathlib import Path
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal

from fly_ruler_core.model.program import ModelProgram

from .generation import BlockRepresentation
from .optimization import OptimizationReport
from .target import EntryContract, _execution_metadata
from .types import Artifact, ArtifactFile

if TYPE_CHECKING:
    from fly_ruler_core.operation import CompilationReport

__all__ = ["ProjectBuild", "SourceProject", "ProjectDescription", "CppInterface"]

_SOURCE_PROJECT_VERSION = 4


@dataclass(frozen=True)
class CppInterface:
    """生成工程实际提供的 C++ 消费入口，不包含模型数学或宿主绝对路径。"""

    version: Literal[1]
    """公共接口版本：实例工作区独占，同一实例串行、不同实例可并行求值。"""
    header: str
    """通过工程的 PUBLIC include 目录包含的模型头路径。"""
    model_type: str
    """包含工程身份的完全限定模型类型。"""
    constructor: Literal["default", "resource_path"]
    """无参数构造，或显式接收资源包 filesystem::path。"""
    c_symbol_prefix: str
    """本工程拥有的 C 定义采用的物理符号前缀。"""

    @classmethod
    def _for_project(cls, identity: str, *, external: bool) -> CppInterface:
        """从发射前已确定的工程身份生成接口，恢复时以同一规则核对。"""
        return cls(
            version=1,
            header=f"flyruler/generated/p_{identity}/model.hpp",
            model_type=f"::flyruler::generated::p_{identity}::Model",
            constructor="resource_path" if external else "default",
            c_symbol_prefix=f"frp_{identity}_",
        )


@dataclass(frozen=True)
class ProjectBuild:
    """独立工程的有效构建要求；也是部署描述中 project 段的格式。"""

    name: str
    """生成器实际采用的规范工程名。"""
    library_target: str
    """消费者可链接的身份限定数学库目标，两类工程语义相同。"""
    smoke_target: str | None
    """独立 C++ 工程的实际 smoke 目标；PX4 为 None。"""
    module_target: str | None
    """PX4 模块目标，与其链接的数学库分开；独立工程为 None。"""
    cpp: CppInterface
    """模型头、类型和构造方式的确定消费接口。"""
    module_name: str | None
    """PX4 实际模块名；独立 C++ 工程为 None。"""
    build_system: Literal["cmake", "px4"]
    """构建入口；读取工程不会启动构建。"""
    cmake_minimum: str | None
    """工程要求的最低 CMake 版本；None 表示由 PX4 checkout 决定。"""
    cxx_standard: int
    """生成 C++ 包装的语言版本。"""
    resource_mode: Literal["none", "external_npz", "embedded"]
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


@dataclass(frozen=True)
class ProjectDescription(ProjectBuild):
    """继承 ProjectBuild 的库目标、C++ 接口与资源设置，并关联实际入口和优化结果。"""

    kind: Literal["cpp_project", "px4_module"]
    """独立 C++ 工程或 PX4 外部模块。"""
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
            if (
                self.build_system != "cmake"
                or self.module_name is not None
                or self.module_target is not None
                or self.smoke_target is None
            ):
                raise ValueError("C++ project requires CMake and no PX4 module")
        elif (
            self.build_system != "px4"
            or not self.module_name
            or self.module_target != f"modules__{self.module_name}"
            or self.smoke_target is not None
        ):
            raise ValueError("PX4 project requires its named external module")
        if (self.resource_mode == "none") != (self.resource_abi_version == 0):
            raise ValueError("Resource mode must describe the effective resource ABI")
        expected_constructor = (
            "resource_path" if self.resource_mode == "external_npz" else "default"
        )
        if self.cpp.constructor != expected_constructor:
            raise ValueError("C++ constructor must match the effective resource mode")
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


@dataclass(frozen=True)
class _ProjectDraft:
    """工程生成器交付的文件与实际构建契约。"""

    files: Mapping[ArtifactFile, Path]
    description: ProjectDescription


def _project_metadata(
    description: ProjectDescription, *, program_key: str
) -> dict[str, object]:
    """把同一份有效工程事实投影给模板和产物，不再由发布编排重组决策。"""
    return {
        "target": description.kind,
        "project": {
            "name": description.name,
            "library_target": description.library_target,
            "smoke_target": description.smoke_target,
            "module_target": description.module_target,
            "cpp": asdict(description.cpp),
            "module_name": description.module_name,
            "build_system": description.build_system,
            "cmake_minimum": description.cmake_minimum,
            "cxx_standard": description.cxx_standard,
            "resource_mode": description.resource_mode,
            "denormal_mode": description.denormal_mode,
            "resource_abi_version": description.resource_abi_version,
            "generator_version": description.generator_version,
            "casadi_version": description.casadi_version,
            "source_target_key": description.source_target_key,
        },
        "optimization": asdict(description.optimization),
        "block_decisions": [asdict(item) for item in description.block_decisions],
        "execution": _execution_metadata(description.entries, program_key),
    }
