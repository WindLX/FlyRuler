"""
FlyRuler 序列化模块

路径分隔符规则：
- System/Subsystem/Block 之间用 `.` 连接
- Port 和其父级用 `::` 连接

示例路径：
- "root.subsys.block::output"
- "root.controller::setpoint"
"""

from .schema import (
    BlockData,
    ConnectionData,
    ExposedPortData,
    PortRef,
    SystemData,
)
from .system_serializer import (
    SystemSerializer,
    dump_system,
    load_system,
)

__all__ = [
    # Schema
    "BlockData",
    "ConnectionData",
    "ExposedPortData",
    "PortRef",
    "SystemData",
    # Serializer
    "SystemSerializer",
    "dump_system",
    "load_system",
]
