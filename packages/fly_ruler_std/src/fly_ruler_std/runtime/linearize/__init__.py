"""线性化模块。

基于 CasADi 符号 Jacobian 计算编译模型的线性状态空间表示。
支持状态变换（相似变换），使 LQR / 极点配置等设计工具可直接使用。
"""

from .result import LinearizationResult
from .solver import LinearizationSolver
from .spec import LinearizationSpec

__all__ = ["LinearizationSpec", "LinearizationSolver", "LinearizationResult"]
