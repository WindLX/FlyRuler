"""产物文件角色及已校验文件闭包的类型化句柄。"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from tempfile import TemporaryDirectory
from types import MappingProxyType
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from fly_ruler_core.operation import CompilationReport
    from fly_ruler_core.operators._requirements import OperatorRequirement

    from .generation import BlockRepresentation
    from .target import EntryContract


type ArtifactKind = Literal[
    "plan",
    "model-program",
    "target-program",
    "source-project",
]
"""artifact 种类字面量。"""
type ArtifactCachePolicy = Literal["reuse", "refresh", "readonly"]
"""缓存策略字面量。"""


class ArtifactFile(StrEnum):
    """artifact 存储发布文件的稳定角色。"""

    SYSTEM_IR = "system_ir"
    """系统 IR 定义。"""
    ASSETS = "assets"
    """外置载荷压缩包。"""
    COMPILED_PLAN = "compiled_plan"
    """序列化后的编译计划。"""
    PREPARED_RESOURCES = "prepared_resources"
    """后端无关的资源数学准备结果。"""
    PLAN_SUMMARY = "plan_summary"
    """计划摘要与维度信息。"""
    BACKEND_SOURCE = "backend_source"
    """生成的后端源码。"""
    LAYOUT = "layout"
    """状态与输入布局说明。"""
    CASADI_FUNCTION_GRAPH = "casadi_function_graph"
    """统一序列化的 CasADi 入口集合，保留各入口之间的共享函数身份。"""
    NATIVE_MODULE = "native_module"
    """编译好的本地模块。"""
    NATIVE_RESOURCE_DESCRIPTION = "native_resource_description"
    """native只读资源布局、模式与ABI描述。"""
    NATIVE_RESOURCES = "native_resources"
    """C++初始化读取的模型绑定NPZ。"""
    NATIVE_RESOURCE_BUILD = "native_resource_build"
    """资源adapter及二进制对象的可重建输入归档。"""
    GENERATED_C_SOURCE = "generated_c_source"
    """生成的 C 源码。"""
    GENERATED_C_UNITS = "generated_c_units"
    """C 编译单元、内部头文件与依赖计划的可搬迁源码归档。"""
    CPP_HEADER = "cpp_header"
    """源码工程的身份限定公共 C++ 模型头文件。"""
    GENERATED_C_HEADER = "generated_c_header"
    """生成的 C 头文件。"""
    WRAPPER_SOURCE = "wrapper_source"
    """本地模块包装源码。"""
    CMAKE_PROJECT = "cmake_project"
    """CMake 工程文件。"""
    PROJECT_INVENTORY = "project_inventory"
    """生成工程文件的相对路径、大小和内容校验清单。"""
    MODEL_INFO = "model_info"
    """模型元信息。"""
    README = "readme"
    """产物说明文档。"""
    CONFIGURE_LOG = "configure_log"
    """配置阶段日志。"""
    BUILD_LOG = "build_log"
    """构建阶段日志。"""


@dataclass(frozen=True)
class Artifact:
    """已验证清单及其全部依赖的不可变视图。

    Args:
        kind: artifact 种类。
        key: artifact 内容键。
        path: artifact 目录。
        cache_hit: 是否来自缓存命中。
        files: 文件角色到路径的映射。
        dependencies: 依赖名到 artifact 的映射。
        metadata: 该 artifact 的元数据。

    Note:
        `files` 是本 artifact 与其依赖暴露文件的并集。存储在加载时拒绝
        重复角色，因此即使在后端或本地 artifact 上调用
        `file(ArtifactFile.COMPILED_PLAN)` 也没有歧义。`dependencies`
        保留具名图，供需要来源而不是文件的调用方使用。
    """

    kind: ArtifactKind
    """artifact 种类。"""
    key: str
    """artifact 内容键。"""
    path: Path
    """artifact 目录。"""
    cache_hit: bool
    """是否来自缓存命中。"""
    files: Mapping[ArtifactFile, Path]
    """文件角色到路径的映射。"""
    dependencies: Mapping[str, Artifact]
    """依赖名到 artifact 的映射。"""
    metadata: Mapping[str, object]
    """该 artifact 的元数据。"""

    _project_files: tuple[Path, ...] = field(default=(), repr=False, compare=False)
    _owner: TemporaryDirectory[str] | None = field(
        default=None, repr=False, compare=False
    )

    def __post_init__(self) -> None:
        """复制文件、依赖及元数据顶层映射并提供只读视图，固定闭包成员所有权。"""
        object.__setattr__(self, "files", MappingProxyType(dict(self.files)))
        object.__setattr__(
            self, "dependencies", MappingProxyType(dict(self.dependencies))
        )
        object.__setattr__(self, "metadata", MappingProxyType(dict(self.metadata)))

    @property
    def manifest_path(self) -> Path:
        """返回生成该描述的清单路径。

        Returns:
            artifact 目录下的 `manifest.json`。
        """
        return self.path / "manifest.json"

    def file(self, role: ArtifactFile) -> Path:
        """返回依赖图中该角色对应的唯一文件。

        Args:
            role: 文件角色。

        Returns:
            该角色对应的文件路径。

        Raises:
            KeyError: 依赖图中不存在该文件角色。
        """
        try:
            return self.files[role]
        except KeyError as error:
            raise KeyError(
                f"FlyRuler {self.kind} artifact {self.key!r} has no {role.value!r} file"
            ) from error

    def dependency(self, kind: str) -> Artifact:
        """返回指定种类的唯一直接或传递依赖。

        Args:
            kind: 目标 artifact 种类。

        Returns:
            匹配的依赖 artifact。

        Raises:
            KeyError: 依赖图中不存在该种类。
            ValueError: 该种类的依赖多于一个，无法确定唯一结果。

        Note:
            清单里的依赖名描述边（例如 `backend`），而 `Artifact.kind`
            描述节点。按节点种类查询，使中间 artifact 新增不同名的边时公开
            查询保持稳定。
        """
        matches: dict[tuple[str, str], Artifact] = {}
        pending = list(self.dependencies.values())
        while pending:
            artifact = pending.pop()
            if artifact.kind == kind:
                matches[(artifact.kind, artifact.key)] = artifact
            pending.extend(artifact.dependencies.values())
        if not matches:
            raise KeyError(
                f"FlyRuler {self.kind} artifact {self.key!r} has no {kind!r} dependency"
            )
        if len(matches) != 1:
            keys = ", ".join(sorted(key for _artifact_kind, key in matches))
            raise ValueError(
                f"FlyRuler {self.kind} artifact {self.key!r} has ambiguous "
                f"{kind!r} dependencies: {keys}"
            )
        return next(iter(matches.values()))


@dataclass(frozen=True)
class ArtifactDraft:
    """目标生成器交付的文件、执行契约与诊断；发布阶段再关联模型身份。"""

    files: Mapping[ArtifactFile, Path]
    """生成文件的角色映射；路径须位于指定暂存目录内。"""
    entries: Mapping[str, EntryContract]
    """生成器实际交付的函数入口及形状。"""
    operator_requirements: tuple[OperatorRequirement, ...]
    """生成图或源码所使用的有序活调用。"""
    block_decisions: tuple[BlockRepresentation, ...]
    """生成时确定的 Block 表示。"""
    native_build: Mapping[str, object] | None = None
    """历史构建诊断；不用于恢复数值契约。"""
    module_name: str | None = None
    """本机构建实际生成的模块名。"""
    report: CompilationReport | None = None
    """生成这些文件时收集的可选诊断。"""

    def __post_init__(self) -> None:
        """固定文件角色与执行入口，不持有或序列化执行资源。"""
        object.__setattr__(self, "files", MappingProxyType(dict(self.files)))
        object.__setattr__(self, "entries", MappingProxyType(dict(self.entries)))
