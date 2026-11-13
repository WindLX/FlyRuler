"""声明句柄、信号和输入值的公开类型。

数值输入采用 NumPy ArrayLike 转换契约，运行时只接受实数和布尔标量、向量、矩阵。
符号容器仅通过 math.vector / math.matrix 显式构造，不作为常量默认值。
"""

from collections.abc import Sequence

from numpy.typing import ArrayLike

from fly_ruler_core._core import PyBlockHandle as BlockHandle
from fly_ruler_core._core import PySignal as Signal
from fly_ruler_core._core import PySubsystemHandle as SubsystemHandle
from fly_ruler_core.model.declaration import ModelDeclaration

__all__ = [
    "Signal",
    "ModelDeclaration",
    "BlockHandle",
    "SubsystemHandle",
    "NumericValue",
    "ExpressionValue",
    "ArrayValue",
]


type NumericValue = ArrayLike
"""可转换为实数或布尔数组的常量；限零至二维，不接受字符串、复数或对象数组。"""
type ExpressionValue = Signal | NumericValue
"""一个符号 Signal 或数值常量；不会把未知对象视为标量。"""
type ArrayValue = NumericValue | Sequence[object]
"""vector/matrix 构造输入；额外允许含 Signal 的规则 Python 序列，由 FFI 校验元素。"""
