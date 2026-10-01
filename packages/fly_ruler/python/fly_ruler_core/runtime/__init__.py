"""fly_ruler_core 的运行时公开入口。

导出已编译模型的向量视图（`CompiledModel`、`VariableView`、`VariableInfo`）
以及后端数组与取值类型别名，供模型代码在不接触编译计划细节的情况下读写扁平
ABI 向量。
"""

from .backend import BuildValue, CasadiArray, JaxArray, NumpyArray, RuntimeInput
from .model import CompiledModel
from .variable import VariableInfo, VariableView

__all__ = [
    "NumpyArray",
    "JaxArray",
    "CasadiArray",
    "BuildValue",
    "RuntimeInput",
    "CompiledModel",
    "VariableInfo",
    "VariableView",
]
