"""配平结果数据结构。"""

from __future__ import annotations

from typing import NamedTuple

from fly_ruler_core.runtime import NumpyArray


class TrimResult(NamedTuple):
    """配平求解结果，含最优状态、输入、输出与求解统计。"""

    success: bool
    """求解器是否收敛。"""

    x_opt: NumpyArray
    """最优连续状态向量，一维扁平数组，顺序与 `x_keys` 一致。"""

    u_opt: NumpyArray
    """最优输入向量，一维扁平数组，顺序与 `u_keys` 一致。"""

    y_opt: NumpyArray
    """最优输出向量，一维扁平数组，顺序与 `y_keys` 一致。"""

    x_dot_opt: NumpyArray
    """最优点的连续状态导数，一维扁平数组。"""

    stats: dict[str, object]
    """求解器返回的原始统计信息。"""

    x_keys: list[str]
    """连续状态的完整路径列表。"""

    u_keys: list[str]
    """输入的完整路径列表。"""

    y_keys: list[str]
    """输出的完整路径列表。"""

    def __repr__(self) -> str:
        """显示收敛状态、最优变量维数、代价与求解器状态摘要。"""
        status = "CONVERGED" if self.success else "FAILED"
        return (
            f"TrimResult(status={status}, "
            f"x_dim={len(self.x_opt)}, u_dim={len(self.u_opt)}, "
            f"y_dim={len(self.y_opt)})"
        )
