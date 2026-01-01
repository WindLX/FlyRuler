from typing import Any

from . import _core
from .base import FlyRulerObject

class PortProxy(FlyRulerObject):
    """端口代理，用于在连接时传递端口引用。
    
    这是一个轻量级包装器，包含对拓扑的引用和端口ID。
    用于简化 `system.connect(block1.output, block2.input)` 语法。
    """

    def __init__(self, topology: _core.PyTopology, id: Any):
        super().__init__(topology, id)

    def get_path(self) -> str:
        """获取端口的完整路径"""
        return self.topology.get_port_path(self.id)

    def __repr__(self) -> str:
        path = self.get_path()
        return f"<PortProxy id={self.id!r} path={path}>"

    def __str__(self) -> str:
        path = self.get_path()
        return f"PortProxy(id={self.id!r}, path={path})"

