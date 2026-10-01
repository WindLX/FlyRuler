"""FlyRuler Core — 飞行器建模与仿真的 Rust 内核 + Python 绑定

Signal-first 公共 API：
    @fr.block / @fr.system + 表达式 IR → PyIrBuilder → Compiler.compile()
"""

from . import backends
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
)
from .api.math_namespace import MathNamespace, math
from .api.resource_namespace import ResourceNamespace, resource
from .artifacts import Artifact, ArtifactCachePolicy, ArtifactFile
from .backend_spec import Backend
from .basic import Dimension, DType, ManifoldType, SO3Integrator, SO3Representation
from .compiler import Compiler, CompilerSpec
from .jax_runtime import JaxRuntimePolicy, configure_jax_runtime
from .progress import (
    CompilationEvent,
    CompilationReport,
    CompilationVerbosity,
)
from .runtime import (
    BuildValue,
    CasadiArray,
    CompiledModel,
    JaxArray,
    NumpyArray,
    RuntimeInput,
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
    # Compiler
    "CompilerSpec",
    "Compiler",
    "CompiledModel",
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
    # Builder
    "PyIrBuilder",
    # Signal-first public API
    "Signal",
    "BlockHandle",
    "BlockDefinition",
    "SubsystemHandle",
    "SystemDefinition",
    "block",
    "system",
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
    "MathNamespace",
    "ResourceNamespace",
    # Types
    "NumpyArray",
    "JaxArray",
    "CasadiArray",
    "BuildValue",
    "RuntimeInput",
    "VariableInfo",
    "VariableView",
]
