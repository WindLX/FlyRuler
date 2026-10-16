"""fly_ruler_core 的运行时公开入口。

导出已编译模型的向量视图（`CompiledModel`、`VariableView`、`VariableInfo`）
以及后端数组与取值类型别名，供模型代码在不接触编译计划细节的情况下读写扁平
ABI 向量。
"""

from .backend import (
    BuildValue,
    CasadiArray,
    CasadiDMArray,
    CasadiMXArray,
    CasadiSXArray,
    JaxArray,
    NumpyArray,
    RuntimeInput,
    TorchArray,
)
from .batch import BatchModel, BatchVariableView
from .functions import (
    CasadiFunctionSet,
    ConstrainFn,
    ContinuousResult,
    DefaultPFn,
    DiscreteFn,
    DiscreteResult,
    FlowFn,
    ObserveFn,
    RuntimeFunctions,
    StepFn,
)
from .model import (
    CasadiFunctionView,
    CasadiModel,
    CompiledModel,
    ModelDescription,
    ModelInspection,
    NativeModel,
    NumericalSettings,
    StatePairInfo,
    TargetKind,
    TargetProvenance,
    TorchModel,
    VariableSpaceDescription,
)
from .optimization import EntryOptimization, OptimizationReport, RemovedBranch
from .variable import VariableInfo, VariableView

__all__ = [
    "EntryOptimization",
    "OptimizationReport",
    "RemovedBranch",
    "NumpyArray",
    "TorchArray",
    "JaxArray",
    "CasadiArray",
    "CasadiDMArray",
    "CasadiSXArray",
    "CasadiMXArray",
    "BuildValue",
    "RuntimeInput",
    "CompiledModel",
    "NativeModel",
    "TorchModel",
    "BatchModel",
    "BatchVariableView",
    "CasadiModel",
    "CasadiFunctionView",
    "RuntimeFunctions",
    "StepFn",
    "DiscreteFn",
    "FlowFn",
    "ObserveFn",
    "ConstrainFn",
    "DefaultPFn",
    "ContinuousResult",
    "DiscreteResult",
    "CasadiFunctionSet",
    "ModelDescription",
    "ModelInspection",
    "VariableSpaceDescription",
    "StatePairInfo",
    "TargetKind",
    "TargetProvenance",
    "NumericalSettings",
    "VariableInfo",
    "VariableView",
]
