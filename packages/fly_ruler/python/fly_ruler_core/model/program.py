"""定义后端无关的已准备模型程序及其唯一模型事实。"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import cast

from fly_ruler_core._core import PyCompiledPlan

from ._identity import _program_key
from .analysis import ModelAnalysis
from .assets import SourceAssets
from .initialization import ModelInitialization
from .layout import ModelLayout
from .resources import PreparedResources
from .settings import ModelSettings

__all__ = ["ModelProgram"]


@dataclass(frozen=True, init=False)
class ModelProgram:
    """拥有完整数值语义、布局、初始化、模型分析与准备资源的模型程序。

    布局和分析来自保存计划；诊断目录来自源 IR。不能另传不一致的投影。
    目标和运行实例组合此对象，不复制模型事实或保存活跃仿真状态。
    """

    plan: PyCompiledPlan = field(repr=False, compare=False)
    """生成与检查共用的 Rust 编译计划。"""
    settings: ModelSettings
    """随模型保存的数值语义。"""
    plan_bytes: bytes = field(repr=False, compare=False)
    """与 plan 对应的原始编码。"""
    plan_key: str
    """准备或恢复阶段提供的计划语义身份。"""
    layout: ModelLayout
    """规范变量布局与状态存储/切空间配对。"""
    initialization: ModelInitialization
    """显式默认值与完整初始向量的唯一打包规则。"""
    analysis: ModelAnalysis
    """与目标裁切策略无关的逻辑根及依赖切片。"""
    assets: SourceAssets = field(repr=False, compare=False)
    """模型拥有的只读或延迟读取资产。"""
    resources: PreparedResources
    """已经固定的后端无关数学准备结果。"""
    program_key: str
    """覆盖计划、设置、布局与准备资源的模型身份。"""
    effect_catalog: Mapping[str, str] | None = field(compare=False)
    """完整诊断路径到组名的只读目录，含构建时裁掉的项。旧产物为 None。"""
    _system_ir_json: str = field(repr=False, compare=False)

    def __init__(
        self,
        *,
        plan_bytes: bytes,
        plan_key: str,
        settings: ModelSettings,
        system_ir: Mapping[str, object],
        assets: SourceAssets,
        resources: PreparedResources,
    ) -> None:
        """从规范计划编码和准备结果构造一致的模型事实。

        Args:
            plan_bytes: 可解码且没有编译错误的 Rust 计划。
            plan_key: 准备或恢复阶段核定的语义计划身份。
            settings: 规范模型数值设置。
            system_ir: 模型源拓扑，name 是根模型名称；保存独立副本。
            assets: 模型只读资产所有者。
            resources: 已准备的数学资源。

        Raises:
            ValueError: 计划有错误、缺少编码/身份或源模型名称无效。
        """
        if not plan_bytes or not plan_key:
            raise ValueError(
                "ModelProgram requires encoded plan bytes and semantic key"
            )
        plan = PyCompiledPlan.from_artifact_bytes(plan_bytes)
        if plan.has_errors:
            raise ValueError("ModelProgram requires an error-free compiled plan")
        name = system_ir.get("name")
        if not isinstance(name, str) or not name:
            raise ValueError("ModelProgram requires a source model name")
        layout = ModelLayout.from_plan(plan, name=name)
        catalog: Mapping[str, str] | None = None
        if "effect_catalog" in system_ir:
            raw_catalog = system_ir["effect_catalog"]
            if not isinstance(raw_catalog, dict):
                raise ValueError("effect_catalog must map effect paths to groups")
            entries: dict[str, str] = {}
            for path, group in cast(dict[object, object], raw_catalog).items():
                if not isinstance(path, str) or not isinstance(group, str):
                    raise ValueError("effect_catalog paths and groups must be strings")
                entries[path] = group
            missing = {
                info.path for info in layout.spaces["effects"].infos
            } - entries.keys()
            if missing:
                raise ValueError(
                    f"effect_catalog is missing retained paths: {sorted(missing)!r}"
                )
            catalog = MappingProxyType(dict(sorted(entries.items())))
        object.__setattr__(self, "effect_catalog", catalog)
        object.__setattr__(self, "plan", plan)
        object.__setattr__(self, "settings", settings)
        object.__setattr__(self, "plan_bytes", plan_bytes)
        object.__setattr__(self, "plan_key", plan_key)
        object.__setattr__(self, "layout", layout)
        object.__setattr__(self, "analysis", ModelAnalysis._from_plan(plan))
        object.__setattr__(
            self,
            "initialization",
            ModelInitialization(
                layout,
                assets,
                {
                    "x": plan.state_defaults,
                    "xd": plan.discrete_state_defaults,
                    "p": plan.param_defaults,
                },
            ),
        )
        object.__setattr__(self, "assets", assets)
        object.__setattr__(self, "resources", resources)
        object.__setattr__(
            self, "program_key", _program_key(plan_key, settings, layout, resources)
        )
        object.__setattr__(self, "_system_ir_json", json.dumps(dict(system_ir)))

    @property
    def system_ir(self) -> Mapping[str, object]:
        """返回独立的 JSON 拓扑副本。"""
        return cast(dict[str, object], json.loads(self._system_ir_json))

    @property
    def name(self) -> str:
        """返回准备或恢复阶段固定的根模型名。"""
        return self.layout.name

    @property
    def effect_groups(self) -> tuple[str, ...] | None:
        """返回目录中的全部组名（去重、排序）；旧产物为 None。"""
        if self.effect_catalog is None:
            return None
        return tuple(sorted(set(self.effect_catalog.values())))
