"""显式 Runge-Kutta 方法的 Butcher 表。

每个表在构造时预计算稀疏权重映射，使 RK 迭代循环里没有
`if a_ij != 0.0` 分支：每个级只需迭代自己的非零前驱。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import ClassVar

# 类型：每级的 (j, w) 列表，对应非零的 a_ij
_ActiveWeights = tuple[tuple[tuple[int, float], ...], ...]
_ActiveB = tuple[tuple[int, float], ...]


@dataclass(frozen=True)
class ButcherTableau:
    """以 Butcher 表描述的显式 Runge-Kutta 方法。

    一个 s 级显式 RK 方法由下式定义：

        k_i = f( t_n + c_i·h,  y_n + h·Σ_{j=1}^{i-1} a_{ij}·k_j )
        y_{n+1} = y_n + h·Σ_{i=1}^{s} b_i·k_i

    其中 a_{ij} 构成严格下三角矩阵，显式方法无需迭代求解。Butcher 表排列
    如下：

        c_1 | a_11  a_12  ...  a_1s
        c_2 | a_21  a_22  ...  a_2s
        ... |  ...
        c_s | a_s1  a_s2  ...  a_ss
            | b_1   b_2   ...  b_s

    由于 a 矩阵中常含大量零元素，本类在构造时自动生成稀疏版本
    `active_weights` 与 `active_b`，用于无分支的步进计算。

    Args:
        name: 方法名，例如 "RK4"。
        order: 全局精度阶数。
        c: 各级时间点，长度为 s。
        a: 下三角系数矩阵，a[i][j] 是级 i 对前级 j 的权重。
        b: 输出权重，长度为 s。
    """

    name: str
    """方法名。"""
    order: int
    """全局精度阶数。"""
    c: tuple[float, ...]
    """各级时间点。"""
    a: tuple[tuple[float, ...], ...]
    """下三角系数矩阵。"""
    b: tuple[float, ...]
    """输出权重。"""

    active_weights: _ActiveWeights = field(init=False)
    """各级 `(j, a_ij)` 非零项的稀疏映射。"""
    active_b: _ActiveB = field(init=False)
    """输出权重 `(j, b_j)` 非零项的稀疏映射。"""

    @staticmethod
    def _sparsify_a(
        a: tuple[tuple[float, ...], ...],
    ) -> _ActiveWeights:
        """Pre-compute `[(j, a_ij) for each stage where a_ij != 0]`."""
        return tuple(tuple((j, w) for j, w in enumerate(row) if w != 0.0) for row in a)

    @staticmethod
    def _sparsify_b(b: tuple[float, ...]) -> _ActiveB:
        """Pre-compute `[(j, b_j) where b_j != 0]`."""
        return tuple((j, w) for j, w in enumerate(b) if w != 0.0)

    def __post_init__(self) -> None:
        object.__setattr__(self, "active_weights", ButcherTableau._sparsify_a(self.a))
        object.__setattr__(self, "active_b", ButcherTableau._sparsify_b(self.b))

    @property
    def stages(self) -> int:
        """返回每步的函数求值次数。

        Returns:
            级数。
        """
        return len(self.c)


# =========================================================================
# 已注册的 tableau
# =========================================================================


class _TableauRegistry:
    """Central registry for all known Butcher tableaux and their aliases."""

    _tableaux: ClassVar[dict[str, ButcherTableau]] = {}
    _aliases: ClassVar[dict[str, str]] = {
        # ---- 别名映射，方便用户使用常见短名 ----
        # Euler 方法
        "ode1": "euler",
        # 中点法（别名与原名相同，此处列出仅为体现显式意图）
        "midpoint": "midpoint",
        # Heun 方法
        "ode2": "heun",
        # Bogacki‑Shampine（三阶嵌入对）
        "bogacki_shampine": "bogacki-shampine",
        "ode3": "bogacki-shampine",
        # 经典四阶 RK4
        "rk4": "rk4",
        "ode4": "rk4",
        # Dormand‑Prince 5(4) 嵌入对
        "dormand_prince5": "dormand-prince_5",
        "dopri5": "dormand-prince_5",
        "ode5": "dormand-prince_5",
        # Dormand‑Prince 8(7) 嵌入对 (DOP853)
        "dormand_prince8": "dormand-prince_8",
        "dop853": "dormand-prince_8",
        "ode8": "dormand-prince_8",
    }

    @classmethod
    def register(cls, tableau: ButcherTableau) -> ButcherTableau:
        """Add a tableau to the registry (key derived from its name)."""
        key = tableau.name.lower().replace(" ", "_")
        cls._tableaux[key] = tableau
        return tableau

    @classmethod
    def get(cls, method: str) -> ButcherTableau | None:
        """Look up a Butcher tableau by name or alias.

        Returns `None` when *method* is not found.
        """
        key = cls._aliases.get(method.lower(), method.lower())
        return cls._tableaux.get(key)


_TableauRegistry.register(
    ButcherTableau(
        name="Euler",
        order=1,
        c=(0.0,),
        a=((),),
        b=(1.0,),
    )
)

_TableauRegistry.register(
    ButcherTableau(
        name="Midpoint",
        order=2,
        c=(0.0, 0.5),
        a=((), (0.5,)),
        b=(0.0, 1.0),
    )
)

_TableauRegistry.register(
    ButcherTableau(
        name="Heun",
        order=2,
        c=(0.0, 1.0),
        a=((), (1.0,)),
        b=(0.5, 0.5),
    )
)

_TableauRegistry.register(
    ButcherTableau(
        name="Bogacki-Shampine",
        order=3,
        c=(0.0, 0.5, 0.75, 1.0),
        a=(
            (),
            (0.5,),
            (0.0, 0.75),
            (2.0 / 9.0, 1.0 / 3.0, 4.0 / 9.0),
        ),
        b=(2.0 / 9.0, 1.0 / 3.0, 4.0 / 9.0, 0.0),
    )
)

_TableauRegistry.register(
    ButcherTableau(
        name="RK4",
        order=4,
        c=(0.0, 0.5, 0.5, 1.0),
        a=((), (0.5,), (0.0, 0.5), (0.0, 0.0, 1.0)),
        b=(1.0 / 6.0, 1.0 / 3.0, 1.0 / 3.0, 1.0 / 6.0),
    )
)

_TableauRegistry.register(
    ButcherTableau(
        name="Dormand-Prince 5",
        order=5,
        c=(0.0, 1.0 / 5.0, 3.0 / 10.0, 4.0 / 5.0, 8.0 / 9.0, 1.0, 1.0),
        a=(
            (),
            (1.0 / 5.0,),
            (3.0 / 40.0, 9.0 / 40.0),
            (44.0 / 45.0, -56.0 / 15.0, 32.0 / 9.0),
            (
                19372.0 / 6561.0,
                -25360.0 / 2187.0,
                64448.0 / 6561.0,
                -212.0 / 729.0,
            ),
            (
                9017.0 / 3168.0,
                -355.0 / 33.0,
                46732.0 / 5247.0,
                49.0 / 176.0,
                -5103.0 / 18656.0,
            ),
            (
                35.0 / 384.0,
                0.0,
                500.0 / 1113.0,
                125.0 / 192.0,
                -2187.0 / 6784.0,
                11.0 / 84.0,
            ),
        ),
        b=(
            35.0 / 384.0,
            0.0,
            500.0 / 1113.0,
            125.0 / 192.0,
            -2187.0 / 6784.0,
            11.0 / 84.0,
            0.0,
        ),
    )
)

_TableauRegistry.register(
    ButcherTableau(
        name="Dormand-Prince 8",
        order=8,
        c=(
            0.0,
            0.05260015195876773,
            0.0789002279381516,
            0.1183503419072274,
            0.2816496580927726,
            1.0 / 3.0,
            0.25,
            0.3076923076923077,
            0.6512820512820513,
            0.6,
            0.8571428571428571,
            1.0,
        ),
        a=(
            (),
            (0.05260015195876773,),
            (0.0197250569845379, 0.0591751709536137),
            (0.02958758547680685, 0.0, 0.08876275643042054),
            (0.2413651341592667, 0.0, -0.8845494793282861, 0.924834003261792),
            (1.0 / 27.0, 0.0, 0.0, 0.17082860872947386, 0.12546768756682242),
            (
                0.037109375,
                0.0,
                0.0,
                0.17025221101954405,
                0.06021653898045596,
                -0.017578125,
            ),
            (
                0.03709200011850479,
                0.0,
                0.0,
                0.17038392571223998,
                0.10726203044637328,
                -0.015319437748624402,
                0.008273789163814023,
            ),
            (
                0.6241109587160757,
                0.0,
                0.0,
                -3.3608926294469414,
                -0.868219346841726,
                27.59209969944671,
                20.154067550477894,
                -43.48988418106996,
            ),
            (
                0.47766253643826434,
                0.0,
                0.0,
                -2.4881146199716677,
                -0.590290826836843,
                21.230051448181193,
                15.279233632882423,
                -33.28821096898486,
                -0.020331201708508627,
            ),
            (
                -0.9371424300859873,
                0.0,
                0.0,
                5.186372428844064,
                1.0914373489967295,
                -8.149787010746927,
                -18.52006565999696,
                22.739487099350505,
                2.4936055526796523,
                -3.0467644718982196,
            ),
            (
                2.273310147516538,
                0.0,
                0.0,
                -10.53449546673725,
                -2.0008720582248625,
                -17.9589318631188,
                27.94888452941996,
                -2.8589982771350235,
                -8.87285693353063,
                12.360567175794303,
                0.6433927460157636,
            ),
        ),
        b=(
            0.054293734116568765,
            0.0,
            0.0,
            0.0,
            0.0,
            4.450312892752409,
            1.8915178993145003,
            -5.801203960010585,
            0.3111643669578199,
            -0.1521609496625161,
            0.20136540080403034,
            0.04471061572777259,
        ),
    )
)


def get_tableau(method: str) -> ButcherTableau | None:
    """按名称或别名查找 Butcher 表。

    Args:
        method: 方法名或别名，大小写不敏感。

    Returns:
        匹配的 Butcher 表；未找到时返回 None。
    """
    return _TableauRegistry.get(method)


__all__ = [
    "ButcherTableau",
    "get_tableau",
]
