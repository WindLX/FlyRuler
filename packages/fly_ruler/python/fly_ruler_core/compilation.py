"""声明表达式规模预算；运行环境负责进程内存限制。"""

from __future__ import annotations

import sys
from collections.abc import Generator
from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass

from ._core import BuildBudgetError as BuildBudgetError


@dataclass(frozen=True)
class BuildLimits:
    """Budgets applied before cloning declaration expression operands.

    Args:
        max_expression_nodes: Largest expanded expression, including wrappers.
        max_expression_depth: Largest expression-tree depth.
        max_total_nodes: Cumulative projected construction/copy work per build;
            counts repeated occurrences, not unique expression IDs or live bytes.
    """

    max_expression_nodes: int = 1_000_000
    """Maximum expanded nodes in one expression."""
    max_expression_depth: int = 512
    """Maximum depth, including transparent signal wrappers."""
    max_total_nodes: int = 20_000_000
    """Maximum cumulative projected expansion/copy nodes per System.build()."""

    def __post_init__(self) -> None:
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
    """Apply declaration budgets to builds in this context, restoring on exit.

    Args:
        limits: Explicit limits; numerical model configuration is unchanged.

    Returns:
        用于 ``with`` 的预算策略上下文管理器。

    Yields:
        Nothing; call the existing ``System.build`` inside the context.
    """
    token = _BUILD_LIMITS.set(limits)
    try:
        yield
    finally:
        _BUILD_LIMITS.reset(token)


__all__ = ["BuildBudgetError", "BuildLimits", "build_limits"]
