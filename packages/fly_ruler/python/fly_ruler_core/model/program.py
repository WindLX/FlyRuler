"""定义模型程序与闭合的生成目标程序。"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import TYPE_CHECKING, Generic, cast

from typing_extensions import TypeVar

from fly_ruler_core.compiler.options import CompileOptions

from .description import ModelDescription
from .settings import ModelSettings
from .target import TargetDescription

if TYPE_CHECKING:
    from fly_ruler_core._core import PyCompiledPlan
    from fly_ruler_core.artifacts import Artifact
    from fly_ruler_core.operation import CompilationReport
    from fly_ruler_core.runtime.loading import LoadedRuntime

    from .assets import SourceAssets
    from .resources import PreparedResources

__all__ = ["ModelProgram", "TargetProgram"]


@dataclass(frozen=True, init=False)
class ModelProgram:
    """保存已检查计划、数值语义、规范布局、准备资源与独立资产。

    Args:
        plan: 通过检查的 Rust 编译计划。
        settings: 随模型保存的数值设置。
        system_ir: 源模型拓扑；与调用方的可变容器隔离。
        plan_bytes: 原始序列化计划字节。
        plan_key: 准备或恢复阶段提供的计划语义身份。
        description: 准备阶段固定的规范模型布局。
        assets: 模型拥有的源资产与准备数学数组。
        resources: 已固定的数学资源结果。
        program_key: 完整模型程序身份。
    """

    plan: PyCompiledPlan
    """生成与检查共用的 Rust 编译计划。"""
    settings: ModelSettings
    """随模型保存的数值语义。"""
    plan_bytes: bytes = field(repr=False, compare=False)
    """原始计划编码；构造对象时保留既有字节。"""
    plan_key: str
    """准备或恢复阶段提供的计划语义身份。"""
    description: ModelDescription
    """规范变量布局与状态存储/切空间配对。"""
    assets: SourceAssets = field(repr=False, compare=False)
    """模型拥有的只读源数据与数学准备数组，可按键延迟读取。"""
    resources: PreparedResources
    """完整的后端无关准备资源，源声明仍由 system_ir 保留。"""
    program_key: str
    """覆盖实际布局、数值设置和准备资源的模型程序身份。"""
    _system_ir_json: str = field(repr=False, compare=False)

    def __init__(
        self,
        plan: PyCompiledPlan,
        settings: ModelSettings,
        system_ir: Mapping[str, object],
        plan_bytes: bytes,
        plan_key: str,
        description: ModelDescription,
        assets: SourceAssets,
        resources: PreparedResources,
        program_key: str,
    ) -> None:
        """组合准备或恢复阶段提供的模型事实。

        Args:
            plan: 通过检查的 Rust 编译计划。
            settings: 模型数值设置。
            system_ir: 可保存和搬迁的源拓扑。
            plan_bytes: 既有计划编码。
            plan_key: 既有计划语义身份。
            description: 已固定的规范模型布局。
            assets: 模型拥有的只读或延迟读取资产映射。
            resources: 已准备的资源事实。
            program_key: 已确定的完整模型程序身份。

        Raises:
            ValueError: 计划包含错误，或缺少计划字节与语义身份。
        """
        if plan.has_errors:
            raise ValueError("ModelProgram requires an error-free compiled plan")
        if not plan_bytes or not plan_key or not program_key:
            raise ValueError(
                "ModelProgram requires encoded plan bytes and semantic key"
            )
        object.__setattr__(self, "plan", plan)
        object.__setattr__(self, "settings", settings)
        object.__setattr__(self, "plan_bytes", plan_bytes)
        object.__setattr__(self, "plan_key", plan_key)
        object.__setattr__(self, "description", description)
        object.__setattr__(self, "assets", assets)
        object.__setattr__(self, "resources", resources)
        object.__setattr__(self, "program_key", program_key)
        object.__setattr__(self, "_system_ir_json", json.dumps(dict(system_ir)))

    @property
    def system_ir(self) -> Mapping[str, object]:
        """返回独立的 JSON 拓扑副本。"""
        return cast(dict[str, object], json.loads(self._system_ir_json))

    @property
    def name(self) -> str:
        """返回准备或恢复阶段固定的根模型名。"""
        return self.description.name


RuntimeT = TypeVar("RuntimeT", covariant=True, default="LoadedRuntime")


@dataclass(frozen=True)
class TargetProgram(Generic[RuntimeT]):
    """将模型程序与确定目标的生成文件闭包关联。"""

    program: ModelProgram
    """生成此目标的后端无关模型程序。"""
    artifact: Artifact
    """包含生成文件完整闭包的不可变产物视图。"""
    description: TargetDescription
    """生成或恢复阶段提供的目标事实。"""
    options: CompileOptions = field(default_factory=CompileOptions)
    """此目标实际使用的生成选项。"""
    compilation_report: CompilationReport | None = None
    """生成过程报告；从路径恢复时可为空。"""

    @property
    def path(self) -> Path:
        """返回闭合目标产物目录。"""
        return self.artifact.path
