"""已编译文件与生成运行时函数的公开描述。

编译器持有内存中的 `CompiledModel`，内部 artifact 存储持有持久化文件。
`Artifact` 是两者之间刻意保持很小的边界：它是一份清单及其依赖图的不可
变、已验证快照。运行时与用户代码因此可以定位文件，而不必了解缓存目录
布局，也不必自己解析 JSON。

Artifact 对象从不发布、修复或惰性发现文件。这些操作属于
`artifact_store`，使校验和验证与依赖环检测各自只有一份实现。
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from types import MappingProxyType
from typing import (
    TYPE_CHECKING,
    Literal,
)

type ArtifactKind = Literal["system", "plan", "program", "native", "project", "bundle"]
"""artifact 种类字面量。"""
type ArtifactCachePolicy = Literal["reuse", "rebuild", "readonly", "off"]
"""缓存策略字面量。"""

if TYPE_CHECKING:
    from ..progress import CompilationReport
    from ..runtime.model import NumericalSettings


class ArtifactFile(StrEnum):
    """artifact 存储发布文件的稳定角色。"""

    SYSTEM_IR = "system_ir"
    """系统 IR 定义。"""
    ASSETS = "assets"
    """外置载荷压缩包。"""
    COMPILED_PLAN = "compiled_plan"
    """序列化后的编译计划。"""
    PLAN_SUMMARY = "plan_summary"
    """计划摘要与维度信息。"""
    BACKEND_SOURCE = "backend_source"
    """生成的后端源码。"""
    LAYOUT = "layout"
    """状态与输入布局说明。"""
    CASADI_FUNCTION_GRAPH = "casadi_function_graph"
    """统一序列化的 CasADi 入口集合，保留各入口之间的共享函数身份。"""
    CONTINUOUS_FUNCTION = "continuous_function"
    """连续部分函数。"""
    DISCRETE_FUNCTION = "discrete_function"
    """离散部分函数。"""
    CONSTRAIN_FUNCTION = "constrain_function"
    """约束函数。"""
    OBSERVE_FUNCTION = "observe_function"
    """纯观测 CasADi 函数。"""
    FLOW_FUNCTION = "flow_function"
    """可变时长连续流函数。"""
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
    GENERATED_C_HEADER = "generated_c_header"
    """生成的 C 头文件。"""
    WRAPPER_SOURCE = "wrapper_source"
    """本地模块包装源码。"""
    CMAKE_PROJECT = "cmake_project"
    """CMake 工程文件。"""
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

    def __post_init__(self) -> None:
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
class ArtifactInfo:
    """可读的 artifact 索引信息。

    Args:
        artifact: 已验证的清单及依赖视图。
        name: 模型或工程名称。
        backend: 后端名称；不适用时为 `None`。
        target: 目标名称；不适用时为 `None`。
        batch_size: 批量大小；非批量目标为 `None`。
        settings: 数值设置；artifact 未携带时为 `None`。
    """

    artifact: Artifact
    """已验证的清单及依赖视图。"""
    name: str
    """模型或工程名称。"""
    backend: str | None
    """后端名称；不适用时为 `None`。"""
    target: str | None
    """目标名称；不适用时为 `None`。"""
    batch_size: int | None
    """批量大小；非批量目标为 `None`。"""
    settings: NumericalSettings | None
    """数值设置；artifact 未携带时为 `None`。"""


@dataclass(frozen=True)
class CodegenProject:
    """导出的 C++ 或 PX4 工程及构建提示。

    Args:
        output_dir: 已生成工程的目录。
        target: 工程目标类型。
        artifact: 持久化工程 artifact；缓存关闭时为 `None`。
        build_hint: 构建该工程的命令提示。
        compilation_report: 生成过程的编译报告。
    """

    output_dir: Path
    """已生成工程的目录。"""
    target: Literal["cpp_project", "px4_module"]
    """工程目标类型。"""
    artifact: Artifact | None
    """持久化工程 artifact；缓存关闭时为 `None`。"""
    build_hint: str
    """构建该工程的命令提示。"""
    compilation_report: CompilationReport
    """生成过程的编译报告。"""


def read_topology(path: str | Path) -> Mapping[str, object]:
    """只读产物中的系统拓扑，不加载执行后端或数值资产。

    Args:
        path: 当前格式的产物目录或 manifest.json。

    Returns:
        系统 IR JSON 对象。

    Raises:
        FileNotFoundError: 清单或拓扑文件缺失。
        ValueError: 格式错误、拓扑歧义、依赖环或校验失败。
    """
    from .topology import read_topology as read

    return read(path)


__all__ = [
    "read_topology",
    "ArtifactKind",
    "ArtifactCachePolicy",
    "ArtifactFile",
    "Artifact",
    "ArtifactInfo",
    "CodegenProject",
]
