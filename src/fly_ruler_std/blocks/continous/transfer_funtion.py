"""
传递函数 Block。

以可控规范型（controllable canonical form）将 SISO 传递函数
实现为连续状态空间模型。

H(s) = (b0* s^n + b1* s^{n-1} + ... + bn) / (s^n + a1* s^{n-1} + ... + an)

内部自动计算可控规范型矩阵 (A, B, C, D)，用户只需提供 num/den 系数。
"""

from typing import Type

from fly_ruler_core import (
    Block,
    BlockConfig,
    BlockDefinition,
    MathBackend,
    Symbol,
    SymbolGroup,
    System,
)
from pydantic import Field

from ...libs.linear_system import controllable_canonical_form
from ..registry import register


class _TransferFunctionConfig(BlockConfig):
    num: list[float] = Field(
        ..., min_length=1, description="Numerator coefficients [b0, b1, ..., bn]"
    )
    den: list[float] = Field(
        ..., min_length=2, description="Denominator coefficients [1, a1, ..., an]"
    )


@register(category="Continuous Systems")
class TransferFunction(Block[_TransferFunctionConfig, Symbol]):
    """
    SISO 传递函数 Block。

    以可控规范型实现连续传递函数：
        H(s) = (b0 s^n + b1 s^{n-1} + ... + bn) / (s^n + a1 s^{n-1} + ... + an)

    状态变量:
        x: 规范型状态向量 (n 维)
    输入变量:
        u: 输入信号 (标量)
    输出变量:
        y: 输出信号 (标量)
    """

    Config = _TransferFunctionConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "transfer_function",
        *,
        parent: System,
        config: _TransferFunctionConfig,
    ):
        super().__init__(backend, name, config=config, parent=parent)
        # 编译期计算可控规范型矩阵
        self._A, self._B, self._C, self._D = controllable_canonical_form(
            config.num, config.den
        )

    @classmethod
    def define(cls, config: _TransferFunctionConfig) -> BlockDefinition:
        n = len(config.den) - 1
        return (
            BlockDefinition()
            .declare_input("u", dim=(1,), desc="Input signal")
            .declare_output("y", dim=(1,), desc="Output signal", source="input")
            .declare_state("x", dim=(n,), desc="State vector")
        )

    def compute_input_dep_outputs(
        self,
        t: Symbol,
        x: SymbolGroup[Symbol],
        xd: SymbolGroup[Symbol],
        u: SymbolGroup[Symbol],
        p: SymbolGroup[Symbol],
    ) -> SymbolGroup[Symbol]:
        C = self.backend.matrix(self._C)
        D = self.backend.matrix(self._D)
        val_x = x.x
        val_u = u.u
        y = C @ val_x + D @ val_u
        return SymbolGroup(y=y)

    def compute_derivatives(
        self,
        t: Symbol,
        x: SymbolGroup[Symbol],
        xd: SymbolGroup[Symbol],
        u: SymbolGroup[Symbol],
        p: SymbolGroup[Symbol],
    ) -> SymbolGroup[Symbol]:
        A = self.backend.matrix(self._A)
        B = self.backend.matrix(self._B)
        val_x = x.x
        val_u = u.u
        dx = A @ val_x + B @ val_u
        return SymbolGroup(x=dx)
