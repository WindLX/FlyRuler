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
