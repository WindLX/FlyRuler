"""Trim result data structure."""

from __future__ import annotations

from typing import NamedTuple

import numpy as np


class TrimResult(NamedTuple):
    """
    配平求解结果。

    Attributes:
        success: 求解器是否收敛
        x_opt: 最优连续状态向量 (平坦)
        u_opt: 最优输入向量 (平坦)
        y_opt: 最优输出向量 (平坦)
        x_dot_opt: 导数在最优点的值
        stats: 求解器返回的统计信息
        x_keys: 连续状态路径列表
        u_keys: 输入路径列表
        y_keys: 输出路径列表
    """

    success: bool
    x_opt: np.ndarray
    u_opt: np.ndarray
    y_opt: np.ndarray
    x_dot_opt: np.ndarray
    stats: dict
    x_keys: list[str]
    u_keys: list[str]
    y_keys: list[str]

    def __repr__(self) -> str:
        status = "CONVERGED" if self.success else "FAILED"
        return (
            f"TrimResult(status={status}, "
            f"x_dim={len(self.x_opt)}, u_dim={len(self.u_opt)}, "
            f"y_dim={len(self.y_opt)})"
        )
