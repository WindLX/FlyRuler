"""FlyRuler Core — 飞行器建模与仿真的 Rust 内核 + Python 绑定

Signal-first 公共 API：
    @fr.block / @fr.system + 表达式 IR → PyIrBuilder → Compiler.compile()
"""

from ._core import (
    PyCompiler,
    PyIrBuilder,
)
from .basic import Dimension, DType, ManifoldIndicesPlan, ManifoldType
from .compiler import CompiledModel, Compiler, CompilerSpec
from .core import (
    IOIR,
    BlockDefinition,
    BlockHandle,
    IndexExpr,
    Interpolator,
    MathBackend,
    MathNamespace,
    ResourceNamespace,
    Signal,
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
    input,
    io,
    math,
    next_step,
    output,
    outputs,
    param,
    resource,
    state,
    system,
)
from .integrator import Integrator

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
    # Signal-first public API
    "Signal",
    "BlockHandle",
    "BlockDefinition",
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
    "io",
    "outputs",
    "connect",
    "math",
    "resource",
    # Backend
    "MathBackend",
    "MathNamespace",
    "ResourceNamespace",
    # Types
    "Symbol",
    "SymbolGroup",
    "VariableRef",
    "VariableSpace",
    "IOIR",
    "IndexExpr",
    "Interpolator",
]
