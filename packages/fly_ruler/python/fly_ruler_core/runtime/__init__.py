"""fly_ruler_core 的运行时公开入口。

导出已编译模型的向量视图（`RuntimeInstance`、`VariableView`）
以及后端数组与取值类型别名，供模型代码在不接触编译计划细节的情况下读写扁平
ABI 向量。
"""

from fly_ruler_core.backend_spec import BackendRuntime
from fly_ruler_core.runtime.backend import (
    BuildValue,
    CasadiArray,
    CasadiDMArray,
    CasadiMXArray,
    CasadiSXArray,
    JaxArray,
    NumpyArray,
    RuntimeInput,
)
from fly_ruler_core.runtime.batch import BatchModel, BatchVariableView
from fly_ruler_core.runtime.bound import BoundProgram
from fly_ruler_core.runtime.functions import (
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
from fly_ruler_core.runtime.instance import (
    CasadiFunctionView,
    CasadiModel,
    NativeModel,
    RuntimeInstance,
)
from fly_ruler_core.runtime.loading import bind
from fly_ruler_core.runtime.optimization import (
    EntryOptimization,
    OptimizationReport,
    RemovedBranch,
)
from fly_ruler_core.runtime.variable import VariableView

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
