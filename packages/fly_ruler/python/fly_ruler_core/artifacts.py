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
    Any,
    Generic,
    Literal,
    Protocol,
    TypedDict,
    TypeVar,
)

ArrayT = TypeVar("ArrayT")
"""后端数组类型变量。"""
ArrayCovT = TypeVar("ArrayCovT", covariant=True)
"""协变的后端数组类型变量。"""
type ArtifactKind = Literal["system", "plan", "backend", "native", "project"]
"""artifact 种类字面量。"""
type ArtifactCachePolicy = Literal["reuse", "rebuild", "readonly", "off"]
"""缓存策略字面量。"""

if TYPE_CHECKING:
    from .runtime.backend import RuntimeInput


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
    CONTINUOUS_FUNCTION = "continuous_function"
    """连续部分函数。"""
    DISCRETE_FUNCTION = "discrete_function"
    """离散部分函数。"""
    CONSTRAIN_FUNCTION = "constrain_function"
    """约束函数。"""
    NATIVE_MODULE = "native_module"
    """编译好的本地模块。"""
    GENERATED_C_SOURCE = "generated_c_source"
    """生成的 C 源码。"""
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


class StepFn(Protocol[ArrayT]):
    """生成单步函数协议，含公开关键字名。"""

    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> tuple[ArrayT, ArrayT, ArrayT, ArrayT]:
        """推进一个连续时间步。

        Args:
            t0: 当前时间。
            x0: 连续状态。
            xd0: 离散状态。
            u: 输入。
            p: 参数。

        Returns:
            更新后的时间、连续状态、离散状态与输出。
        """
        ...


class DiscreteFn(Protocol[ArrayT]):
    """生成单步离散函数协议，含公开关键字名。"""

    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> tuple[ArrayT, ArrayT, ArrayT, ArrayT]:
        """推进一个离散时间步。

        Args:
            t0: 当前时间。
            x0: 连续状态。
            xd0: 离散状态。
            u: 输入。
            p: 参数。

        Returns:
            更新后的时间、连续状态、离散状态与输出。
        """
        ...


class ConstrainFn(Protocol[ArrayT]):
    """生成约束函数协议，含公开关键字名。"""

    def __call__(
        self,
        t0: float | RuntimeInput[ArrayT],
        x0: RuntimeInput[ArrayT],
        xd0: RuntimeInput[ArrayT],
        u: RuntimeInput[ArrayT],
        p: RuntimeInput[ArrayT],
    ) -> ArrayT:
        """计算带约束的连续状态。

        Args:
            t0: 当前时间。
            x0: 连续状态。
            xd0: 离散状态。
            u: 输入。
            p: 参数。

        Returns:
            施加声明的状态约束后的连续状态。
        """
        ...


class DefaultPFn(Protocol[ArrayCovT]):
    """生成默认参数函数协议，含公开关键字名。"""

    def __call__(self) -> ArrayCovT:
        """返回参数的默认值。

        Returns:
            默认参数数组。
        """
        ...


class ResourceSpec(TypedDict, total=False):
    """与 Rust IR 并行携带的 Python 侧资源数据。

    Note:
        Rust 只存储 `path`、`name` 与 `kind` 元数据；完整的查表数据
        保存在这里，并由代码生成烘焙进生成代码。
    """

    kind: str
    """资源种类。"""
    path: str
    """资源路径。"""
    name: str
    """资源名称。"""
    grid_points: list[Any]
    """查表网格点。"""
    values: Any
    """查表数据。"""
    method: str
    """插值方法。"""
    n_out: int
    """输出数量。"""
    output_shape: tuple[int, ...]
    """输出形状。"""


type ResourceMap = dict[str, ResourceSpec]
"""资源名到资源数据的映射。"""


@dataclass
class GeneratedModule(Generic[ArrayT]):
    """代码生成函数与元数据的容器。

    Args:
        source_code: 生成的后端源码。
        continuous_fn: 连续部分单步函数。
        discrete_fn: 离散部分单步函数，默认 None。
        constrain_fn: 约束函数，默认 None。
        default_p_fn: 默认参数函数，默认 None。
        n_x: 连续状态维度，默认 0。
        n_xdot: 状态导数维度，默认 0。
        n_xd: 离散状态维度，默认 0。
        n_p: 参数维度，默认 0。
        n_u: 输入维度，默认 0。
        n_y: 输出维度，默认 0。
        n_e: 效应维度，默认 0。
    """

    source_code: str
    """生成的后端源码。"""
    continuous_fn: StepFn[ArrayT]
    """连续部分单步函数。"""
    discrete_fn: DiscreteFn[ArrayT] | None = None
    """离散部分单步函数。"""
    constrain_fn: ConstrainFn[ArrayT] | None = None
    """约束函数。"""
    default_p_fn: DefaultPFn[ArrayT] | None = None
    """默认参数函数。"""

    n_x: int = 0
    """连续状态维度。"""
    n_xdot: int = 0
    """状态导数维度。"""
    n_xd: int = 0
    """离散状态维度。"""
    n_p: int = 0
    """参数维度。"""
    n_u: int = 0
    """输入维度。"""
    n_y: int = 0
    """输出维度。"""
    n_e: int = 0
    """效应维度。"""


__all__ = [
    "ArtifactKind",
    "ArtifactCachePolicy",
    "ArtifactFile",
    "Artifact",
    "StepFn",
    "DiscreteFn",
    "ConstrainFn",
    "DefaultPFn",
    "ResourceSpec",
    "ResourceMap",
    "GeneratedModule",
]
