"""配平模块。

定点配平工具：
- TrimSpec: 配平目标配置
- TrimSolver: 配平求解器
- TrimResult: 配平结果
"""

from .result import TrimResult
from .solver import TrimSolver
from .spec import BoundValue, ConstraintValue, OptionalConstraintValue, TrimSpec

__all__ = [
    "BoundValue",
    "ConstraintValue",
    "OptionalConstraintValue",
    "TrimSpec",
    "TrimSolver",
    "TrimResult",
]
