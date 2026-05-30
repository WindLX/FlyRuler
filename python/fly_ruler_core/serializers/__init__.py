"""
FlyRuler 序列化模块

路径分隔符规则：
- System/Subsystem/Block 之间用 `.` 连接
- Port 和其父级用 `::` 连接

示例路径：
- "root.subsys.block::output"
- "root.controller::setpoint"
"""

from .schema import BlockSchema, ConnectionSchema, InterfaceAliasSchema, SystemSchema
from .system_serializer import dump_system, dump_system_to_file

__all__ = [
    "BlockSchema",
    "ConnectionSchema",
    "InterfaceAliasSchema",
    "SystemSchema",
    "dump_system",
    "dump_system_to_file",
]
