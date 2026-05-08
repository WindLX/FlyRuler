from typing import Generic, TypeVar

from .._core import BlockId, PortId, PyTopology, SystemId

IdType = TypeVar("IdType", PortId, BlockId, SystemId)


class FlyRulerObject(Generic[IdType]):
    """所有 FlyRuler 对象的基类，持有 Topology 引用和自身 ID"""

    _topo: PyTopology
    _id: IdType
    _type_name: str
    _path: str

    def __init__(
        self,
        topology: PyTopology,
        id: IdType,
    ):
        self._topo = topology
        self._id = id
        self._type_name = self._get_type_name()
        self._path = self._get_path()

    def _get_type_name(self) -> str:
        if isinstance(self._id, SystemId):
            return "System"
        elif isinstance(self._id, BlockId):
            return "Block"
        elif isinstance(self._id, PortId):
            return "Port"
        else:
            raise NotImplementedError(
                f"Type name retrieval not implemented for object type {type(self)}"
            )

    def _get_path(self) -> str:
        """获取对象的完整路径"""
        if isinstance(self.id, SystemId):
            return self.topology.get_system_path(self.id)
        elif isinstance(self.id, BlockId):
            return self.topology.get_block_path(self.id)
        elif isinstance(self.id, PortId):
            return self.topology.get_port_path(self.id)
        else:
            raise NotImplementedError(
                f"Path retrieval not implemented for object type {type(self)}"
            )

    @property
    def topology(self) -> PyTopology:
        return self._topo

    @property
    def id(self) -> IdType:
        return self._id

    @property
    def path(self) -> str:
        return self._path

    def __eq__(self, other: object) -> bool:
        return (
            isinstance(other, FlyRulerObject)
            and self._id == other._id
            and self._topo is other._topo
        )

    def __hash__(self) -> int:
        return hash((self._topo, self._id))

    def __str__(self) -> str:
        return f"{self._type_name}(id={self._id}, path={self._path})"

    def __repr__(self) -> str:
        return f"<{self._type_name} id={self._id} path={self._path}>"
