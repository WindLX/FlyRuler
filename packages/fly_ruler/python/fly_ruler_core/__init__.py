"""FlyRuler Core：飞行器建模与仿真的 Rust 内核与 Python 绑定。

Signal-first 公共 API：`@fr.block` / `@fr.system` 加表达式 IR，经
`PyIrBuilder` 由 `Compiler.compile()` 编译为后端模型。
"""

from . import backends, ops, targets
from ._core import (
    PyBlockHandle as BlockHandle,
)
from ._core import (
    PyIrBuilder,
)
from ._core import (
    PySignal as Signal,
)
from ._core import (
    PySubsystemHandle as SubsystemHandle,
)
from .api import (
    BlockDefinition,
    SystemDefinition,
    block,
    connect,
    constrain,
    dstate,
    dynamics,
    effects,
    export,
    input,
    jacobian,
    next_step,
    output,
    param,
    state,
    system,
    time,
)
from .api.math_namespace import math
from .api.resource_namespace import resource
from .artifacts import Artifact, ArtifactCachePolicy, ArtifactFile
from .backend_spec import Backend
from .basic import Dimension, DType, ManifoldType, SO3Integrator, SO3Representation
from .casadi_options import CasadiOptions
from .compilation import (
    BuildBudgetError,
    BuildLimits,
    build_limits,
)
from .compiler import Compiler, CompilerSpec
from .jax_runtime import JaxRuntimePolicy, configure_jax_runtime
from .payloads import PayloadPolicy, payload_policy
from .progress import (
    CompilationEvent,
    CompilationReport,
    CompilationVerbosity,
)
from .runtime import (
    BatchModel,
    BatchVariableView,
    BuildValue,
    CasadiArray,
    CasadiModel,
    CompiledModel,
    FlowFn,
    JaxArray,
    NativeModel,
    NumpyArray,
    RuntimeInput,
    TorchArray,
    TorchModel,
    VariableInfo,
    VariableView,
)

__all__ = [
    # 类型别名
    "Dimension",
    "DType",
    "ManifoldType",
    "SO3Representation",
    "SO3Integrator",
    # 编译器
    "BuildBudgetError",
    "BuildLimits",
    "PayloadPolicy",
    "payload_policy",
    "build_limits",
    "CompilerSpec",
    "CasadiOptions",
    "Compiler",
    "CompiledModel",
    "FlowFn",
    "CasadiModel",
    "NativeModel",
    "TorchModel",
    "BatchModel",
    "BatchVariableView",
    "Backend",
    "Artifact",
    "ArtifactFile",
    "ArtifactCachePolicy",
    "CompilationEvent",
    "CompilationReport",
    "CompilationVerbosity",
    "JaxRuntimePolicy",
    "configure_jax_runtime",
    "backends",
    "targets",
    "ops",
    # 构建器
    "PyIrBuilder",
    # 信号优先的公开 API
    "Signal",
    "BlockHandle",
    "BlockDefinition",
    "SubsystemHandle",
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
    "effects",
    "dynamics",
    "next_step",
    "constrain",
    "export",
    "connect",
    "math",
    "resource",
    # 类型
    "NumpyArray",
    "TorchArray",
    "JaxArray",
    "CasadiArray",
    "BuildValue",
    "RuntimeInput",
    "VariableInfo",
    "VariableView",
]
