"""定义由目标绑定创建的执行资源。"""

from dataclasses import dataclass

from fly_ruler_core.runtime.functions import CasadiFunctionSet, RuntimeFunctions


@dataclass(frozen=True)
class BoundProgram[ArrayT]:
    """保存一次绑定创建的执行函数和可选 CasADi 适配。"""

    functions: RuntimeFunctions[ArrayT]
    """绑定后的连续、离散、约束、流与观测函数。"""
    casadi: CasadiFunctionSet | None = None
    """保存图的数值及符号适配；非 CasADi 目标为 None。"""


__all__ = ["BoundProgram"]
