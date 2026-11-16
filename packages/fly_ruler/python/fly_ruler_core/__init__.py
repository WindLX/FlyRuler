"""FlyRuler 统一用户入口：声明模型，并按阶段准备、生成、绑定与交付。

用户代码使用 ``import fly_ruler_core as fr``：声明直接调用 ``fr.block``、
``fr.state`` 等入口；编译、目标选择、执行、保存与工程导出分别使用
``fr.compiler``、``fr.targets``、``fr.runtime``、``fr.artifacts`` 和
``fr.projects``。对象契约与实现仍归所属公开模块，不在包根重复包装。
"""

from fly_ruler_core.codegen.options import CompileOptions
from fly_ruler_core.model.settings import ModelSettings

from . import api, artifacts, compiler, projects, runtime, targets
from .api import (
    BlockDefinition,
    BuildBudgetError,
    BuildOptions,
    ConfiguredBlockDefinition,
    ConfiguredSystemDefinition,
    SystemDefinition,
    block,
    build_options,
    connect,
    constrain,
    dstate,
    dynamics,
    effect,
    export,
    input,
    jacobian,
    math,
    next_step,
    output,
    param,
    resource,
    state,
    system,
    time,
)
from .operation import OperationContext

__all__ = [
    "api",
    "compiler",
    "targets",
    "runtime",
    "artifacts",
    "projects",
    "ModelSettings",
    "CompileOptions",
    "OperationContext",
    "BuildOptions",
    "build_options",
    "BuildBudgetError",
    "BlockDefinition",
    "ConfiguredBlockDefinition",
    "ConfiguredSystemDefinition",
    "SystemDefinition",
    "block",
    "system",
    "time",
    "input",
    "jacobian",
    "state",
    "dstate",
    "param",
    "output",
    "effect",
    "dynamics",
    "next_step",
    "constrain",
    "export",
    "connect",
    "math",
    "resource",
]
