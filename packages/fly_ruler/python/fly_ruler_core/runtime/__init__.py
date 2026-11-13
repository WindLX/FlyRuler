"""fly_ruler_core 的运行时公开入口。

导出已编译模型的向量视图（`RuntimeInstance`、`VariableView`）
以及后端数组与取值类型别名，供模型代码在不接触编译计划细节的情况下读写扁平
ABI 向量。
"""

from fly_ruler_core.model.description import (
    EntryOptimization,
    OptimizationReport,
    RemovedBranch,
)

from .backend import (
    BuildValue,
    CasadiArray,
    CasadiDMArray,
    CasadiMXArray,
    CasadiSXArray,
    JaxArray,
    NumpyArray,
    RuntimeInput,
)
from .batch import BatchModel, BatchVariableView
from .bound import BoundProgram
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
from .instance import CasadiFunctionView, CasadiModel, NativeModel, RuntimeInstance
from .loading import bind
from .protocols import BackendRuntime
from .variable import VariableView

__all__ = [
    "bind",
    "BoundProgram",
    "BackendRuntime",
    "EntryOptimization",
    "OptimizationReport",
    "RemovedBranch",
    "NumpyArray",
    "JaxArray",
    "CasadiArray",
    "CasadiDMArray",
    "CasadiSXArray",
    "CasadiMXArray",
    "BuildValue",
    "RuntimeInput",
    "RuntimeInstance",
    "NativeModel",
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
    "VariableView",
]
