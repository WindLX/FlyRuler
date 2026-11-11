"""提供声明句柄与信号的显式类型别名。"""

from fly_ruler_core._core import PyBlockHandle as BlockHandle
from fly_ruler_core._core import PyIrBuilder
from fly_ruler_core._core import PySignal as Signal
from fly_ruler_core._core import PySubsystemHandle as SubsystemHandle

__all__ = ["Signal", "PyIrBuilder", "BlockHandle", "SubsystemHandle"]
