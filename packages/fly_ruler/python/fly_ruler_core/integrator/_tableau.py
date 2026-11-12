"""显式 Runge-Kutta 方法的不可变数学定义。"""

from dataclasses import dataclass, field
from math import fsum, isclose, isfinite

type _ActiveWeights = tuple[tuple[tuple[int, float], ...], ...]
"""外层按级排列；每级保存非零的 `(前驱级索引, a_ij)`，索引从零开始。"""
type _ActiveB = tuple[tuple[int, float], ...]
"""最终组合中非零的 `(级索引, b_j)`，索引从零开始。"""


def _normalize_method_name(name: str) -> str:
    """将方法名称转成目录键：小写化，并把空格替换为下划线。"""
    return name.lower().replace(" ", "_")


@dataclass(frozen=True)
class _ButcherTableau:
    """保存显式 RK 主公式、方法身份与派生稀疏权重。

    构造时检查结构和一阶一致性；声明阶数另由数值回归验证。
    系数使用压缩的严格下三角表示，第 i 行恰有 i 个元素。
    数学定义及代码生成时序见[固定步长积分](/dev/components/core/18-integrator)。

    Args:
        id: 小写且不含空格的规范名称，用于目录查询。
        name: 用于展示的方法名称。
        order: 主公式的声明阶数，必须为正整数。
        c: 各级无量纲时间系数，非空。
        a: 严格下三角系数，第 i 行长度为 i。
        b: 输出权重，与 c 等长。
        aliases: 方法别名；与系数一起声明，不执行全局注册。

    Raises:
        TypeError: 名称、阶数、系数容器或系数类型非法。
        ValueError: 名称为空、阶数非法、维度不符或系数违反一致性。
    """

    id: str
    """方法的规范名称。"""
    name: str
    """方法的显示名称。"""
    order: int
    """主公式的声明阶数。"""
    c: tuple[float, ...]
    """各级无量纲时间系数。"""
    a: tuple[tuple[float, ...], ...]
    """压缩的严格下三角系数。"""
    b: tuple[float, ...]
    """输出权重。"""
    aliases: tuple[str, ...] = ()
    """由本方法定义拥有的查询别名。"""
    active_weights: _ActiveWeights = field(init=False, repr=False, compare=False)
    """各级 `(j, a_ij)` 非零前驱，由 a 派生。"""
    active_b: _ActiveB = field(init=False, repr=False, compare=False)
    """最终组合的 `(j, b_j)` 非零权重，由 b 派生。"""

    def __post_init__(self) -> None:
        """检查方法身份、显式结构和系数一致性，再生成稀疏权重。"""
        # 名称属于方法定义；构造对象不注册到目录。
        if not isinstance(self.aliases, tuple):
            raise TypeError("_ButcherTableau.aliases must be a tuple")
        for name in (self.id, self.name, *self.aliases):
            if not isinstance(name, str):
                raise TypeError("Integrator names must be strings")
            if not name.strip():
                raise ValueError("Integrator names must not be empty")
        if self.id != _normalize_method_name(self.id):
            raise ValueError("_ButcherTableau.id must be lowercase without spaces")
        if len({_normalize_method_name(alias) for alias in self.aliases}) != len(
            self.aliases
        ):
            raise ValueError("_ButcherTableau.aliases must be unique")
        if not isinstance(self.order, int) or isinstance(self.order, bool):
            raise TypeError("_ButcherTableau.order must be a positive integer")
        if self.order < 1:
            raise ValueError("_ButcherTableau.order must be a positive integer")
        # 冻结定义只能持有不可变系数容器。
        if not all(isinstance(values, tuple) for values in (self.a, self.b, self.c)):
            raise TypeError("_ButcherTableau coefficients must use tuples")
        if not self.c or len(self.a) != self.stages or len(self.b) != self.stages:
            raise ValueError(
                "_ButcherTableau a, b and c must have the same nonzero length"
            )
        for i, row in enumerate(self.a):
            if not isinstance(row, tuple):
                raise TypeError("_ButcherTableau a rows must use tuples")
            if len(row) != i:
                raise ValueError(
                    f"Explicit RK row {i} must have exactly {i} coefficients"
                )
        for values in (*self.a, self.b, self.c):
            for value in values:
                if not isinstance(value, int | float) or isinstance(value, bool):
                    raise TypeError("_ButcherTableau coefficients must be real numbers")
                if not isfinite(value):
                    raise ValueError("_ButcherTableau coefficients must be finite")
        # 只检查结构与一致性；高阶阶条件由数学依据和数值回归维护。
        for i, row in enumerate(self.a):
            if not isclose(fsum(row), self.c[i], rel_tol=1e-12, abs_tol=1e-12):
                raise ValueError(f"Explicit RK row {i} must sum to c[{i}]")
        if not isclose(fsum(self.b), 1.0, rel_tol=1e-12, abs_tol=1e-12):
            raise ValueError("_ButcherTableau b weights must sum to one")
        # 稀疏权重是派生数据，不接受另一份调用方输入。
        object.__setattr__(
            self,
            "active_weights",
            tuple(
                tuple((j, weight) for j, weight in enumerate(row) if weight != 0.0)
                for row in self.a
            ),
        )
        object.__setattr__(
            self,
            "active_b",
            tuple((j, weight) for j, weight in enumerate(self.b) if weight != 0.0),
        )

    @property
    def stages(self) -> int:
        """返回表中声明的级数。

        Returns:
            级数；不代表经过优化或跨步复用后的实际 RHS 调用次数。
        """
        return len(self.c)
