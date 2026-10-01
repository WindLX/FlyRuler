"""FlyRuler 积分器包。

只保留 Butcher 表：代码生成会直接把表内联进产物。运行期积分器类已经移除，
其职责由 `_emit_discrete_fn` 中生成积分循环取代。
"""

from .tableau import ButcherTableau, get_tableau

__all__ = [
    "ButcherTableau",
    "get_tableau",
]
