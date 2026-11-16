"""与原始生成操作耗时分离的持久化生成决策。"""

from dataclasses import dataclass
from typing import Literal

__all__ = ["BlockRepresentation"]


@dataclass(frozen=True)
class BlockRepresentation:
    """一个 Block 的实际 CasADi 表示选择、裁切结果和决策依据。"""

    path: str
    """Block 完整路径。"""
    mode: Literal["mx", "sx"]
    """实际选择的图表示。"""
    source: str
    """选择来源，例如 override 或 default。"""
    reason: str
    """实际选择的解释。"""
    cost: int
    """预计标量成本；-1 表示生成器无法估算。"""
    budget: int
    """本次选择所用的 SX 成本预算。"""
    pruned: bool = False
    """此 Block 是否未进入实际执行。"""

    def _metadata(self) -> dict[str, str | int | float | bool]:
        """投影生成源码和产物共用的标量记录，不另建平行决策类型。"""
        return {
            "path": self.path,
            "mode": self.mode,
            "source": self.source,
            "reason": self.reason,
            "cost": self.cost,
            "budget": self.budget,
            "pruned": self.pruned,
        }
