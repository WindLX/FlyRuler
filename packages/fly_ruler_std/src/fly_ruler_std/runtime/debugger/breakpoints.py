from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Callable, Any

from .core import DebugContext


class Breakpoint(ABC):
    @abstractmethod
    def should_break(self, context: "DebugContext") -> bool:
        pass


class TimeBreakpoint(Breakpoint):
    """在特定时间暂停"""

    def __init__(self, time: float, tolerance: float = 1e-4):
        self.target_time = time
        self.tolerance = tolerance
        self._hit = False

    def should_break(self, context: "DebugContext") -> bool:
        if self._hit:
            return False  # 只触发一次
        if context.t >= self.target_time:
            self._hit = True
            return True
        return False


class ConditionalBreakpoint(Breakpoint):
    """当 lambda 表达式为真时暂停"""

    def __init__(self, condition: Callable[[Any], bool], description: str):
        self.condition = condition
        self.description = description

    def should_break(self, context: "DebugContext") -> bool:
        # 上下文提供了方便访问数据的接口
        return self.condition(context)
