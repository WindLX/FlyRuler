"""
零极点 Block。

将零极点形式转换为传递函数系数，再以可控规范型实现。
H(s) = k * ((s-z1)(s-z2)...(s-zm)) / ((s-p1)(s-p2)...(s-pn))

内部自动转换为可控规范型矩阵 (A, B, C, D)，用户只需提供零点/极点/增益。
"""

from typing import Type

import numpy as np
from fly_ruler_core.core import (
    Block,
    BlockConfig,
    BlockDefinition,
    ForwardResult,
    MathBackend,
    Symbol,
    SymbolGroup,
    System,
)
from pydantic import Field

from ...libs.linear_system import controllable_canonical_form
from ..registry import register


class _ZeroPoleConfig(BlockConfig):
    zeros: list[complex] = Field(default_factory=list, description="Zero locations")
    poles: list[complex] = Field(default_factory=list, description="Pole locations")
    gain: float = Field(1.0, description="System gain")


@register(category="Continuous Systems")
class ZeroPole(Block[_ZeroPoleConfig, Symbol]):
    """
    零极点形式 Block。

    自动将零极点转换为传递函数系数，以可控规范型实现。
        H(s) = k * Pi(s - zi) / Pi(s - pi)

    状态变量:
        x: 规范型状态向量 (n 维，n = len(poles))
    输入变量:
        u: 输入信号 (标量)
    输出变量:
        y: 输出信号 (标量)
    """

    Config = _ZeroPoleConfig

    def __init__(
        self,
        backend: Type[MathBackend[Symbol]],
        name: str = "zero_pole",
        *,
        parent: System,
        config: _ZeroPoleConfig,
    ):
        super().__init__(backend, name, config=config, parent=parent)
        # 编译期：零极点 -> 多项式系数 -> 可控规范型矩阵
        num_poly = np.real(np.poly(config.zeros)) * config.gain
        den_poly = np.real(np.poly(config.poles))
        self._A, self._B, self._C, self._D = controllable_canonical_form(
            num_poly, den_poly
        )

    @classmethod
    def define(cls, config: _ZeroPoleConfig) -> BlockDefinition:
        n = len(config.poles)
        return (
            BlockDefinition()
            .declare_input("u", dim=(1,), desc="Input signal")
            .declare_output("y", dim=(1,), desc="Output signal")
            .declare_state("x", dim=(n,), desc="State vector")
        )

    def forward(
        self,
        t: Symbol,
        x: SymbolGroup[Symbol],
        xd: SymbolGroup[Symbol],
        u: SymbolGroup[Symbol],
        p: SymbolGroup[Symbol],
    ) -> ForwardResult[Symbol]:
        # 将编译期计算的 numpy 矩阵转为后端符号常量
        A = self.backend.matrix(self._A)
        B = self.backend.matrix(self._B)
        C = self.backend.matrix(self._C)
        D = self.backend.matrix(self._D)

        val_x = x.x
        val_u = u.u

        dx = A @ val_x + B @ val_u
        y = C @ val_x + D @ val_u

        return ForwardResult(
            y=SymbolGroup(y=y),
            x_dot=SymbolGroup(x=dx),
        )
