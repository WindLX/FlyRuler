"""仿真循环子包：任务、上下文与同步/异步执行器。"""

from .context import SimulationContext
from .helpers import make_discrete_model_task
from .runner import AsyncRealtimeLoop, SyncLoop, run_async_realtime, run_sync
from .task import (
    DEFAULT_STAGE_ORDER,
    LoopStats,
    LoopTask,
    OverrunPolicy,
    TaskMode,
)

__all__ = [
    "DEFAULT_STAGE_ORDER",
    "AsyncRealtimeLoop",
    "LoopStats",
    "LoopTask",
    "OverrunPolicy",
    "SimulationContext",
    "SyncLoop",
    "TaskMode",
    "make_discrete_model_task",
    "run_async_realtime",
    "run_sync",
]
