"""FlyRuler core package organized by declaration and runtime stage."""

# Re-export Rust types under their Python names
from .._core import PyBlockHandle as BlockHandle  # noqa: F401
from .._core import PyIrBuilder  # noqa: F401
from .._core import PySignal as Signal  # noqa: F401
from .api import (
    BlockDefinition,
    MathNamespace,
    ResourceNamespace,
    SystemDefinition,
    block,
    connect,
    constrain,
    current_scope,
    dstate,
    dynamics,
    effects,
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
from .runtime import (
    IndexExpr,
    Interpolator,
    MathBackend,
    Symbol,
    SymbolGroup,
    VariableRef,
    VariableSpace,
)

__all__ = [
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
    "outputs",
    "connect",
    "math",
    "resource",
    "MathNamespace",
    "ResourceNamespace",
    "MathBackend",
    "Interpolator",
    "Symbol",
    "SymbolGroup",
    "IndexExpr",
    "VariableRef",
    "VariableSpace",
    "PyIrBuilder",
]
