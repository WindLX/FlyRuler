"""
Unit tests for fly_ruler_core.core.base module.
"""

from unittest.mock import MagicMock

from fly_ruler_core.core.base import FlyRulerObject


class TestFlyRulerObject:
    """Tests for the FlyRulerObject base class."""

    def test_init_with_system_id(self, mock_topology, mock_system_id):
        """Test initialization with a SystemId."""
        obj = FlyRulerObject(mock_topology, mock_system_id)

        assert obj.topology == mock_topology
        assert obj.id == mock_system_id

    def test_init_with_block_id(self, mock_topology, mock_block_id):
        """Test initialization with a BlockId."""
        obj = FlyRulerObject(mock_topology, mock_block_id)

        assert obj.topology == mock_topology
        assert obj.id == mock_block_id

    def test_init_with_port_id(self, mock_topology, mock_port_id):
        """Test initialization with a PortId."""
        obj = FlyRulerObject(mock_topology, mock_port_id)

        assert obj.topology == mock_topology
        assert obj.id == mock_port_id

    def test_path_property_system(self, mock_topology, mock_system_id):
        """Test path property returns correct value for System."""
        mock_topology.get_system_path.return_value = "TestSystem"

        obj = FlyRulerObject(mock_topology, mock_system_id)

        assert obj.path == "TestSystem"

    def test_path_property_block(self, mock_topology, mock_block_id):
        """Test path property returns correct value for Block."""
        mock_topology.get_block_path.return_value = "TestSystem.TestBlock"

        obj = FlyRulerObject(mock_topology, mock_block_id)

        assert obj.path == "TestSystem.TestBlock"

    def test_path_property_port(self, mock_topology, mock_port_id):
        """Test path property returns correct value for Port."""
        mock_topology.get_port_path.return_value = "TestSystem.TestBlock.test_port"

        obj = FlyRulerObject(mock_topology, mock_port_id)

        assert obj.path == "TestSystem.TestBlock.test_port"

    def test_equality_same_object(self, mock_topology, mock_system_id):
        """Test that the same object is equal to itself."""
        obj1 = FlyRulerObject(mock_topology, mock_system_id)

        assert obj1 == obj1

    def test_equality_different_objects_same_id(self, mock_topology, mock_system_id):
        """Test that two objects with the same ID and topology are equal."""
        obj1 = FlyRulerObject(mock_topology, mock_system_id)
        obj2 = FlyRulerObject(mock_topology, mock_system_id)

        assert obj1 == obj2

    def test_equality_different_objects_different_id(
        self, mock_topology, mock_block_id
    ):
        """Test that objects with different IDs are not equal."""
        # Use different mock IDs - create a new one since mock_block_id is shared
        from fly_ruler_core._core import BlockId

        # Create two different BlockId instances
        mock_id1 = BlockId()
        mock_id2 = BlockId()

        obj1 = FlyRulerObject(mock_topology, mock_id1)
        obj2 = FlyRulerObject(mock_topology, mock_id2)

        assert obj1 != obj2

    def test_equality_different_topology(self, mock_system_id):
        """Test that objects with different topologies are not equal."""
        topo1 = MagicMock()
        topo2 = MagicMock()

        obj1 = FlyRulerObject(topo1, mock_system_id)
        obj2 = FlyRulerObject(topo2, mock_system_id)

        assert obj1 != obj2

    def test_hash_consistency(self, mock_topology, mock_system_id):
        """Test that hash is consistent for the same object."""
        obj = FlyRulerObject(mock_topology, mock_system_id)

        # Hash should be the same for the same object
        assert hash(obj) == hash(obj)

    def test_hash_same_for_equal_objects(self, mock_topology, mock_system_id):
        """Test that equal objects have the same hash."""
        obj1 = FlyRulerObject(mock_topology, mock_system_id)
        obj2 = FlyRulerObject(mock_topology, mock_system_id)

        assert hash(obj1) == hash(obj2)

    def test_str_representation(self, mock_topology, mock_system_id):
        """Test string representation of the object."""
        mock_topology.get_system_path.return_value = "TestSystem"

        obj = FlyRulerObject(mock_topology, mock_system_id)
        str_repr = str(obj)

        assert "System" in str_repr
        assert "TestSystem" in str_repr

    def test_repr_representation(self, mock_topology, mock_block_id):
        """Test repr representation of the object."""
        mock_topology.get_block_path.return_value = "TestSystem.TestBlock"

        obj = FlyRulerObject(mock_topology, mock_block_id)
        repr_str = repr(obj)

        assert "Block" in repr_str
        assert "TestSystem.TestBlock" in repr_str

    def test_path_cached(self, mock_topology, mock_system_id):
        """Test that path is cached after initialization."""
        mock_topology.get_system_path.return_value = "CachedPath"

        obj = FlyRulerObject(mock_topology, mock_system_id)

        # Access path multiple times
        _ = obj.path
        _ = obj.path

        # get_system_path should only be called once (during init)
        mock_topology.get_system_path.assert_called_once_with(mock_system_id)
