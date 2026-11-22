"""模型程序、生成目标与源码工程的文件闭包入口。

产物层统一角色、描述、文件完整性、闭包保存与发布。编译器返回模型或目标程序，
执行实例由 runtime.bind 独立创建。open 提供轻量只读视图；read_program 和
read_target/read_project 恢复阶段事实；save 交付可搬迁的完整闭包。
"""

from __future__ import annotations

from pathlib import Path
from typing import (
    TYPE_CHECKING,
)

from .description import DeploymentDescription
from .generation import BlockRepresentation
from .optimization import EntryOptimization, OptimizationReport
from .project import CppInterface, ProjectBuild, ProjectDescription, SourceProject
from .reader import ArtifactReader
from .target import (
    ArgumentContract,
    EntryContract,
    NativeAbi,
    NativeOptions,
    TargetDescription,
    TargetKind,
    TargetProgram,
)

if TYPE_CHECKING:
    from fly_ruler_core.model.program import ModelProgram

from .types import (
    Artifact,
    ArtifactCachePolicy,
    ArtifactFile,
    ArtifactKind,
)

__all__ = [
    "SourceProject",
    "DeploymentDescription",
    "CppInterface",
    "ProjectBuild",
    "ProjectDescription",
    "read_project",
    "BlockRepresentation",
    "EntryOptimization",
    "OptimizationReport",
    "TargetProgram",
    "TargetDescription",
    "TargetKind",
    "ArgumentContract",
    "EntryContract",
    "NativeAbi",
    "NativeOptions",
    "Artifact",
    "ArtifactKind",
    "ArtifactCachePolicy",
    "open",
    "read_program",
    "read_target",
    "save",
    "ArtifactReader",
    "ArtifactFile",
]


def open(path: str | Path) -> ArtifactReader:
    """打开轻量只读产物视图。

    Args:
        path: 当前格式产物目录或manifest.json路径。

    Returns:
        只消费请求文件、不加载执行引擎的读取器。
    """
    return ArtifactReader(Path(path))


def read_program(path: str | Path) -> ModelProgram:
    """从闭合产物恢复模型计划、设置与资源，不绑定运行后端。

    Args:
        path: 模型、目标或工程产物目录或manifest.json。

    Returns:
        恢复的 ModelProgram，不依赖原声明函数或有效的目标执行契约。

    Raises:
        ValueError: 模型设置字段缺失、未知或无效，或模型身份与布局不一致。
    """
    from .codec import _read_program as decode

    return decode(path)


def read_target(path: str | Path) -> TargetProgram:
    """恢复确定目标的文件闭包与模型事实。

    Args:
        path: 保存的目标目录或 manifest.json 路径。

    Returns:
        已校验的目标程序及其模型事实；执行函数由 runtime.bind 另行绑定。

    Raises:
        ValueError: 产物不是受支持的目标，或声明的文件损坏。
        FileNotFoundError: 闭包中声明的文件缺失。
    """
    from .codec import _read_target as decode

    return decode(path)


def read_project(path: str | Path) -> SourceProject:
    """恢复源码工程及其模型事实，不导入原提供者、不重新生成或构建。

    Args:
        path: 工程目录或 manifest.json 路径。

    Returns:
        校验通过的 SourceProject，路径与构建提示对应当前目录。

    Raises:
        ValueError: 类型、版本、工程事实或文件闭包不一致。
        FileNotFoundError: 库存声明的文件缺失。
    """
    from .codec import _read_project as decode

    return decode(path)


def save(
    value: ModelProgram | TargetProgram[object] | SourceProject,
    *,
    output_dir: str | Path,
    overwrite: bool = False,
) -> Path:
    """将模型、目标或源码工程文件闭包原子保存到可搬迁目录。

    Args:
        value: ModelProgram、TargetProgram 或 SourceProject，不接受当前运行状态。
        output_dir: 完整产物输出目录。
        overwrite: 是否替换非空输出目录。

    Returns:
        保存目录的绝对路径。
    """
    from ._publication import _save as write

    return write(value, output_dir=output_dir, overwrite=overwrite)
