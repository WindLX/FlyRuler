"""声明表达式规模预算；运行环境负责进程内存限制。"""

from __future__ import annotations

import sys
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from fly_ruler_core._core import BuildBudgetError

__all__ = ["BuildBudgetError", "BuildLimits", "build_limits"]


@dataclass(frozen=True)
class BuildLimits:
    """声明表达式的实际 DAG 规模预算。

    Args:
        max_expression_nodes: 单个已登记表达式根可达的去重节点上限，包含信号包装。
        max_expression_depth: 依赖深度上限，包含信号包装。
        max_total_nodes: 每次构建累计新建声明节点上限，包含丢弃的临时节点；
            共享子图与句柄克隆不重复计数。封口时也核对 IR 保留节点总量；
            不代表内存字节数。
    """

    max_expression_nodes: int = 1_000_000
    """单个已登记表达式根可达的实际节点上限。"""
    max_expression_depth: int = 512
    """最大依赖深度，包含透明信号包装。"""
    max_total_nodes: int = 20_000_000
    """每次 System.build() 的累计新建声明节点上限。"""

    def __post_init__(self) -> None:
        """检查预算为平台可表示的正整数，拒绝 bool 和隐式数值转换。"""
        for name, value in (
            ("max_expression_nodes", self.max_expression_nodes),
            ("max_expression_depth", self.max_expression_depth),
            ("max_total_nodes", self.max_total_nodes),
        ):
            if type(value) is not int or value <= 0 or value > sys.maxsize:
                raise ValueError(f"{name} must be a positive platform-sized integer")


_DEFAULT_LIMITS = BuildLimits()
_BUILD_LIMITS: ContextVar[BuildLimits] = ContextVar(
    "flyruler_build_limits", default=_DEFAULT_LIMITS
)


@contextmanager
def build_limits(limits: BuildLimits) -> Generator[None]:
    """为上下文中新启动的构建设置预算，退出时恢复外层策略。

    Args:
        limits: 显式声明预算，不改变模型数值配置。

    Returns:
        用于 ``with`` 的预算策略上下文管理器。

    Yields:
        无返回值；在上下文中调用原有 ``System.build``。
    """
    token = _BUILD_LIMITS.set(limits)
    try:
        yield
    finally:
        _BUILD_LIMITS.reset(token)
