"""
Unit tests for fly_ruler_core.core.system module.
"""

from unittest.mock import MagicMock, patch

import pytest
from fly_ruler_core.core.interface import InputSpec, OutputSpec
from fly_ruler_core.core.system import System


class TestSystem:
    """Tests for the System class."""

    @pytest.fixture
    def mock_backend(self):
        """Create a mock backend class."""
        backend = MagicMock()
        return backend

    @pytest.fixture
    def root_system(self, mock_backend, mock_topology):
        """Create a root System (no parent)."""
        # Set up path return value before creating the system
        # (path is cached on first access)
        mock_topology.get_system_path.return_value = "RootSystem"
        # Patch the PyTopology constructor to return our mock
        with patch("fly_ruler_core.core.system.PyTopology", return_value=mock_topology):
            return System(backend=mock_backend, name="RootSystem")

    @pytest.fixture
    def child_system(self, root_system):
        """Create a child System."""
        return root_system.add_subsystem("ChildSystem")

    def test_root_system_creation(self, root_system, mock_backend, mock_topology):
        """Test creating a root system."""
        assert root_system.name == "RootSystem"
        assert root_system.backend == mock_backend

    def test_root_system_has_topology(self, root_system, mock_topology):
        """Test that root system has topology."""
        assert root_system.topology is mock_topology

    def test_root_system_empty_subsystems(self, root_system):
        """Test that root system starts with empty subsystems."""
        assert root_system.subsystems == {}

    def test_root_system_empty_blocks(self, root_system):
        """Test that root system starts with empty blocks."""
        assert root_system.blocks == {}

    def test_root_system_empty_connections(self, root_system):
        """Test that root system starts with empty connections."""
        assert root_system.connections == []

    def test_root_system_empty_exposed_ports(self, root_system):
        """Test that root system starts with empty exposed ports."""
        assert root_system.exposed_input_ports == {}
        assert root_system.exposed_output_ports == {}

    def test_add_subsystem(self, root_system):
        """Test adding a subsystem."""
        child = root_system.add_subsystem("ChildSystem")

        assert child.name == "ChildSystem"
        assert "ChildSystem" in root_system.subsystems
        assert root_system.subsystems["ChildSystem"] is child

    def test_add_multiple_subsystems(self, root_system):
        """Test adding multiple subsystems."""
        _child1 = root_system.add_subsystem("Subsystem1")
        _child2 = root_system.add_subsystem("Subsystem2")

        assert len(root_system.subsystems) == 2
        assert "Subsystem1" in root_system.subsystems
        assert "Subsystem2" in root_system.subsystems

    def test_subsystem_parent_reference(self, root_system, child_system):
        """Test that subsystem references parent topology."""
        assert child_system.topology is root_system.topology

    def test_nested_subsystems(self, root_system):
        """Test creating nested subsystems."""
        level1 = root_system.add_subsystem("Level1")
        level2 = level1.add_subsystem("Level2")

        assert "Level1" in root_system.subsystems
        assert "Level2" in level1.subsystems
        assert level2 in root_system.subsystems["Level1"].subsystems.values()

    def test_add_block(self, root_system):
        """Test adding a block to the system."""
        # Create a mock block class
        mock_block_cls = MagicMock()
        mock_block_instance = MagicMock()
        mock_block_cls.return_value = mock_block_instance

        block = root_system.add_block(mock_block_cls, "TestBlock")

        mock_block_cls.assert_called_once()
        assert block is mock_block_instance
        assert "TestBlock" in root_system.blocks
        assert root_system.blocks["TestBlock"] is block

    def test_add_block_with_config(self, root_system):
        """Test adding a block with configuration."""
        mock_block_cls = MagicMock()
        mock_block_instance = MagicMock()
        mock_block_cls.return_value = mock_block_instance
        config = {"gain": 2.0}

        root_system.add_block(mock_block_cls, "TestBlock", config=config)

        # Verify config was passed
        call_kwargs = mock_block_cls.call_args.kwargs
        assert call_kwargs.get("config") == config

    def test_add_multiple_blocks(self, root_system):
        """Test adding multiple blocks."""
        mock_block_cls = MagicMock()

        root_system.add_block(mock_block_cls, "Block1")
        root_system.add_block(mock_block_cls, "Block2")
        root_system.add_block(mock_block_cls, "Block3")

        assert len(root_system.blocks) == 3
        assert "Block1" in root_system.blocks
        assert "Block2" in root_system.blocks
        assert "Block3" in root_system.blocks

    def test_connect_ports(self, root_system):
        """Test connecting two ports."""
        # Create mock ports
        src_port = MagicMock()
        dst_port = MagicMock()

        root_system.connect(src_port, dst_port)

        # Verify topology.connect was called
        root_system.topology.connect.assert_called_once_with(src_port.id, dst_port.id)

        # Verify connection was recorded
        assert len(root_system.connections) == 1
        assert root_system.connections[0] == (src_port, dst_port)

    def test_connect_multiple_ports(self, root_system):
        """Test connecting multiple port pairs."""
        for _ in range(3):
            src = MagicMock()
            dst = MagicMock()
            root_system.connect(src, dst)

        assert len(root_system.connections) == 3

    def test_expose_input(self, root_system):
        """Test exposing an input port."""
        target_port = MagicMock()
        target_port.id = MagicMock()
        target_port.path = "block::input"
        target_port.spec = InputSpec(
            name="input", dim=(1,), dtype="Float", description="", unit=""
        )

        root_system.expose_input("external_input", target_port)

        root_system.topology.expose_input.assert_called_once()
        assert "external_input" in root_system.exposed_input_ports

    def test_expose_output(self, root_system):
        """Test exposing an output port."""
        target_port = MagicMock()
        target_port.id = MagicMock()
        target_port.path = "block::output"
        target_port.spec = OutputSpec(
            name="output", dim=(1,), dtype="Float", description="", unit=""
        )

        root_system.expose_output("external_output", target_port)

        root_system.topology.expose_output.assert_called_once()
        assert "external_output" in root_system.exposed_output_ports

    def test_getattr_subsystem(self, root_system):
        """Test accessing subsystem via __getattr__."""
        child = root_system.add_subsystem("Child")

        # Access via attribute
        accessed = root_system.Child

        assert accessed is child

    def test_getattr_block(self, root_system):
        """Test accessing block via __getattr__."""
        mock_block_cls = MagicMock()
        block = root_system.add_block(mock_block_cls, "TestBlock")

        # Access via attribute
        accessed = root_system.TestBlock

        assert accessed is block

    def test_getattr_exposed_input(self, root_system):
        """Test accessing exposed input via __getattr__."""
        target_port = MagicMock()
        target_port.id = MagicMock()
        target_port.path = "block::input"
        target_port.spec = InputSpec(
            name="input", dim=(1,), dtype="Float", description="", unit=""
        )
        root_system.expose_input("input_port", target_port)

        accessed = root_system.input_port

        assert accessed is root_system.exposed_input_ports["input_port"]

    def test_getattr_exposed_output(self, root_system):
        """Test accessing exposed output via __getattr__."""
        target_port = MagicMock()
        target_port.id = MagicMock()
        target_port.path = "block::output"
        target_port.spec = OutputSpec(
            name="output", dim=(1,), dtype="Float", description="", unit=""
        )
        root_system.expose_output("output_port", target_port)

        accessed = root_system.output_port

        assert accessed is root_system.exposed_output_ports["output_port"]

    def test_getattr_nonexistent_raises_error(self, root_system):
        """Test that accessing nonexistent attribute raises AttributeError."""
        with pytest.raises(AttributeError) as exc_info:
            _ = root_system.Nonexistent

        assert "Nonexistent" in str(exc_info.value)

    def test_system_str_representation(self, root_system):
        """Test string representation of system."""
        root_system.topology.get_system_path.return_value = "RootSystem"
        str_repr = str(root_system)

        assert "System" in str_repr
        assert "RootSystem" in str_repr

    def test_system_repr_representation(self, root_system):
        """Test repr representation of system."""
        root_system.topology.get_system_path.return_value = "RootSystem"
        repr_str = repr(root_system)

        assert "System" in repr_str
