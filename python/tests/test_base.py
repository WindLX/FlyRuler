"""
Unit tests for fly_ruler_core.core.base module.

使用真实的 PyTopology 和 ID 类型进行测试。
"""

from fly_ruler_core._core import BlockId, PortId, PyTopology, SystemId
from fly_ruler_core.core.base import FlyRulerObject


class TestFlyRulerObject:
    """Tests for the FlyRulerObject base class."""

    def test_init_with_system_id(
        self, topology: PyTopology, system_id: SystemId
    ) -> None:
        """Test initialization with a SystemId."""
        obj = FlyRulerObject(topology, system_id)

        assert obj.topology is topology
        assert obj.id == system_id

    def test_init_with_block_id(self, topology: PyTopology, block_id: BlockId) -> None:
        """Test initialization with a BlockId."""
        obj = FlyRulerObject(topology, block_id)

        assert obj.topology is topology
        assert obj.id == block_id

    def test_init_with_port_id(self, topology: PyTopology, port_id: PortId) -> None:
        """Test initialization with a PortId."""
        obj = FlyRulerObject(topology, port_id)

        assert obj.topology is topology
        assert obj.id == port_id

    def test_path_property_system(
        self, topology: PyTopology, system_id: SystemId
    ) -> None:
        """Test path property returns correct value for System."""
        obj = FlyRulerObject(topology, system_id)

        assert obj.path == topology.get_system_path(system_id)

    def test_path_property_block(self, topology: PyTopology, block_id: BlockId) -> None:
        """Test path property returns correct value for Block."""
        obj = FlyRulerObject(topology, block_id)

        assert obj.path == topology.get_block_path(block_id)

    def test_path_property_port(self, topology: PyTopology, port_id: PortId) -> None:
        """Test path property returns correct value for Port."""
        obj = FlyRulerObject(topology, port_id)

        assert obj.path == topology.get_port_path(port_id)

    def test_equality_same_object(
        self, topology: PyTopology, system_id: SystemId
    ) -> None:
        """Test that the same object is equal to itself."""
        obj1 = FlyRulerObject(topology, system_id)

        assert obj1 == obj1

    def test_equality_different_objects_same_id(
        self, topology: PyTopology, system_id: SystemId
    ) -> None:
        """Test that two objects with the same ID and topology are equal."""
        obj1 = FlyRulerObject(topology, system_id)
        obj2 = FlyRulerObject(topology, system_id)

        assert obj1 == obj2

    def test_equality_different_objects_different_id(
        self, topology: PyTopology
    ) -> None:
        """Test that objects with different IDs are not equal."""
        bid1 = topology.add_block(topology.root, "block_a", False)
        bid2 = topology.add_block(topology.root, "block_b", False)

        obj1 = FlyRulerObject(topology, bid1)
        obj2 = FlyRulerObject(topology, bid2)

        assert obj1 != obj2

    def test_equality_different_topology(self, system_id: SystemId) -> None:
        """Test that objects with different topologies are not equal."""
        topo1 = PyTopology()
        topo2 = PyTopology()

        obj1 = FlyRulerObject(topo1, system_id)
        obj2 = FlyRulerObject(topo2, system_id)

        assert obj1 != obj2

    def test_hash_consistency(self, topology: PyTopology, system_id: SystemId) -> None:
        """Test that hash is consistent for the same object."""
        obj = FlyRulerObject(topology, system_id)

        assert hash(obj) == hash(obj)

    def test_hash_same_for_equal_objects(
        self, topology: PyTopology, system_id: SystemId
    ) -> None:
        """Test that equal objects have the same hash."""
        obj1 = FlyRulerObject(topology, system_id)
        obj2 = FlyRulerObject(topology, system_id)

        assert hash(obj1) == hash(obj2)

    def test_str_representation(
        self, topology: PyTopology, system_id: SystemId
    ) -> None:
        """Test string representation of the object."""
        expected_path = topology.get_system_path(system_id)

        obj = FlyRulerObject(topology, system_id)
        str_repr = str(obj)

        assert "System" in str_repr
        assert expected_path in str_repr

    def test_repr_representation(self, topology: PyTopology, block_id: BlockId) -> None:
        """Test repr representation of the object."""
        expected_path = topology.get_block_path(block_id)

        obj = FlyRulerObject(topology, block_id)
        repr_str = repr(obj)

        assert "Block" in repr_str
        assert expected_path in repr_str

    def test_path_cached(self, topology: PyTopology, system_id: SystemId) -> None:
        """Test that path is cached after initialization (computed once in __init__)."""
        obj = FlyRulerObject(topology, system_id)

        # path is set during __init__, so accessing it just returns the cached value
        path = obj.path

        assert path == topology.get_system_path(system_id)
