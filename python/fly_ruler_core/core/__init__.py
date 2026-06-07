"""FlyRuler core package organized by declaration and runtime stage."""

# Re-export Rust types under their Python names
from .._core import PyBlockHandle as BlockHandle
from .._core import PyIrBuilder
from .._core import PySignal as Signal
from .._core import PySubsystemHandle as SubsystemHandle
from .api import (
    BlockDefinition,
    MathNamespace,
    ResourceNamespace,
    SystemDefinition,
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
from .runtime import (
    Backend,
    CasADiBackend,
    IndexExpr,
    JAXBackend,
    NumPyBackend,
    Symbol,
    SymbolGroup,
    VariableRef,
    VariableSpace,
)

__all__ = [
    "Backend",
    "BlockHandle",
    "BlockDefinition",
    "CasADiBackend",
    "JAXBackend",
    "NumPyBackend",
    "Signal",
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
    "Symbol",
    "SymbolGroup",
    "IndexExpr",
    "VariableRef",
    "VariableSpace",
    "PyIrBuilder",
]
