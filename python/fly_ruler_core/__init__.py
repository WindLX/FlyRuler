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
    CasADiBackend,
    IndexExpr,
    JAXBackend,
    MathNamespace,
    NumPyBackend,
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
    param,
    resource,
    state,
    system,
)
from .codegen.models import CompiledModel
from .integrator.tableau import ButcherTableau, get_tableau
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
    "ButcherTableau",
    "get_tableau",
    # Backend protocol
    "Backend",
    "CasADiBackend",
    "JAXBackend",
    "NumPyBackend",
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
    "connect",
    "math",
    "resource",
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
