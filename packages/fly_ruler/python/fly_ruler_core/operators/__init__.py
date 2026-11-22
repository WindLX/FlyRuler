"""显式注册用户算子的后端实现，不参与模型数学声明。"""

from ._registry import (
    BackendImplementation,
    OperatorBackend,
    OperatorCapability,
    OperatorFunction,
    register,
)
from ._requirements import OperatorRequirement

__all__ = [
    "OperatorRequirement",
    "BackendImplementation",
    "OperatorFunction",
    "OperatorBackend",
    "OperatorCapability",
    "register",
]
