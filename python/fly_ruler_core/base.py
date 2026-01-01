from typing import Any

from . import _core


class FlyRulerObject:
    """所有 FlyRuler 对象的基类，持有 Topology 引用和自身 ID"""

    def __init__(self, topology: _core.PyTopology, id: Any):
        self._topo = topology
        self._id = id

    @property
    def id(self) -> Any:
        return self._id

    @property
    def topology(self) -> _core.PyTopology:
        return self._topo

    def __eq__(self, other):
        return (
            isinstance(other, FlyRulerObject)
            and self._id == other._id
            and self._topo is other._topo
        )

    def __hash__(self):
        return hash((id(self._topo), self._id))


class PortProxy:
    """端口代理，用于在连接时传递端口引用。
    
    这是一个轻量级包装器，包含对拓扑的引用和端口ID。
    用于简化 `system.connect(block1.output, block2.input)` 语法。
    """

    def __init__(self, topology: _core.PyTopology, port_id: Any):
        self.topology = topology
        self.port_id = port_id

    @property
    def id(self) -> Any:
        """获取端口ID（别名，兼容原有代码）"""
        return self.port_id

    def get_path(self) -> str:
        """获取端口的完整路径"""
        return self.topology.get_port_path(self.port_id)

    def __repr__(self) -> str:
        path = self.get_path()
        return f"<PortProxy id={self.port_id!r} path={path}>"

    def __str__(self) -> str:
        path = self.get_path()
        return f"PortProxy(id={self.port_id!r}, path={path})"

    def __hash__(self) -> int:
        return hash(self.port_id)

    def __eq__(self, other) -> bool:
        if isinstance(other, PortProxy):
            return self.port_id == other.port_id
        return False
