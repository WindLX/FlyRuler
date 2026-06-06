"""FlyRuler Core — 飞行器建模与仿真的 Rust 内核 + Python 绑定

Signal-first 公共 API：
    @fr.block / @fr.system + 表达式 IR → PyIrBuilder → Compiler.compile()
"""

from ._core import (
    PyIrBuilder,
)
from .basic import Dimension, DType, ManifoldIndicesPlan, ManifoldType
from .compiler import Compiler, CompilerSpec
from .core import (
    Backend,
    BlockDefinition,
    BlockHandle,
    IndexExpr,
    MathNamespace,
    ResourceNamespace,
    Signal,
    SubsystemHandle,
    Symbol,
    SymbolGroup,
    SystemDefinition,
    VariableRef,
    VariableSpace,
    block,
    connect,
    constrain,
    dstate,
    dynamics,
    effects,
    export,
    input,
    math,
    next_step,
    output,
    outputs,
    param,
    resource,
    state,
    system,
)
from .integrator import (
    Integrator,
    IntegratorType,
    PassthroughIntegrator,
    create_integrator,
)
from .serializers import dump_system, dump_system_to_file

__all__ = [
    # 类型别名
    "Dimension",
    "DType",
    "ManifoldType",
    "ManifoldIndicesPlan",
    # Compiler
    "CompilerSpec",
    "Compiler",
    "CompiledModel",
    # Builder
    "PyIrBuilder",
    # 积分器
    "Integrator",
    "IntegratorType",
    "PassthroughIntegrator",
    "create_integrator",
    # Signal-first public API
    "Signal",
    "BlockHandle",
    "BlockDefinition",
    "SubsystemHandle",
    "SystemDefinition",
    "block",
    "system",
    "input",
    "state",
    "dstate",
    "param",
    "output",
    "effects",
    "dynamics",
    "next_step",
    "constrain",
    "export",
    "outputs",
    "connect",
    "math",
    "resource",
    # Backend
    "Backend",
    "MathNamespace",
    "ResourceNamespace",
    # Types
    "Symbol",
    "SymbolGroup",
    "VariableRef",
    "VariableSpace",
    "IndexExpr",
    "dump_system",
    "dump_system_to_file",
]
