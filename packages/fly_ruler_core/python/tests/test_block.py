"""
Unit tests for fly_ruler_core.core.block module.
"""

from unittest.mock import MagicMock

import pytest


class TestBlock:
    """Tests for the Block base class."""

    @pytest.fixture
    def mock_backend(self):
        """Create a mock backend class."""
        backend = MagicMock()
        return backend

    @pytest.fixture
    def simple_block_class(self):
        """Create a simple Block class for testing."""
        from fly_ruler_core.core.block import ConfiglessBlock

        class SimpleBlock(ConfiglessBlock):
            """A simple block for testing."""

            pass

        return SimpleBlock

    def test_block_creation(self, simple_block_class, mock_backend, mock_topology):
        """Test creating a block."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        assert block.name == "TestBlock"
        assert block.backend == mock_backend
        mock_system.topology.add_block.assert_called_once()

    def test_block_is_direct_feedthrough_default(
        self, simple_block_class, mock_backend, mock_topology
    ):
        """Test that is_direct_feedthrough defaults to True."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        assert block.is_direct_feedthrough is True

    def test_block_is_direct_feedthrough_false(
        self, simple_block_class, mock_backend, mock_topology
    ):
        """Test setting is_direct_feedthrough to False."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend,
            name="TestBlock",
            parent=mock_system,
            is_direct_feedthrough=False,
        )

        assert block.is_direct_feedthrough is False

    def test_block_has_topology(self, simple_block_class, mock_backend, mock_topology):
        """Test that block has topology reference."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        assert block.topology is mock_system.topology

    def test_block_has_id(self, simple_block_class, mock_backend, mock_topology):
        """Test that block has an ID."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        assert block.id is not None

    def test_block_empty_ports_by_default(
        self, simple_block_class, mock_backend, mock_topology
    ):
        """Test that block starts with empty port dictionaries."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        assert block.inputs == {}
        assert block.outputs == {}
        assert block.states == {}
        assert block.discrete_states == {}
        assert block.params == {}

    def test_block_empty_probes_by_default(
        self, simple_block_class, mock_backend, mock_topology
    ):
        """Test that block starts with empty probes."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        assert block.probes == {}

    def test_block_compute_outputs_returns_empty_by_default(
        self, simple_block_class, mock_backend, mock_topology
    ):
        """Test that compute_outputs returns empty dict by default."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        result = block.compute_outputs(t=0.0, x={}, xd={}, u={}, p={})

        assert result == {}

    def test_block_compute_derivatives_returns_empty_by_default(
        self, simple_block_class, mock_backend, mock_topology
    ):
        """Test that compute_derivatives returns empty dict by default."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        result = block.compute_derivatives(t=0.0, x={}, xd={}, u={}, p={})

        assert result == {}

    def test_block_compute_next_step_returns_empty_by_default(
        self, simple_block_class, mock_backend, mock_topology
    ):
        """Test that compute_next_step returns empty dict by default."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        result = block.compute_next_step(t=0.0, x={}, xd={}, u={}, p={})

        assert result == {}

    def test_block_probe(self, simple_block_class, mock_backend, mock_topology):
        """Test probing a value."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        mock_value = MagicMock()
        result = block.probe("test_probe", mock_value)

        assert result is mock_value
        assert "test_probe" in block.probes
        assert block.probes["test_probe"] is mock_value

    def test_block_reset_probes(self, simple_block_class, mock_backend, mock_topology):
        """Test resetting probes."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        # Add some probes
        block.probe("probe1", 1.0)
        block.probe("probe2", 2.0)

        # Reset
        block.reset_probes()

        assert block.probes == {}

    def test_block_doc(self, simple_block_class, mock_backend, mock_topology):
        """Test block doc property."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        doc = block.doc

        assert "TestBlock" in doc
        assert "Block Definition" in doc

    def test_block_str_representation(
        self, simple_block_class, mock_backend, mock_topology
    ):
        """Test string representation of block."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()
        # Set up path mock
        mock_topology.get_block_path.return_value = "TestSystem.TestBlock"

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        str_repr = str(block)

        assert "Block" in str_repr
        assert "TestBlock" in str_repr

    def test_block_repr_representation(
        self, simple_block_class, mock_backend, mock_topology
    ):
        """Test repr representation of block."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        repr_str = repr(block)

        assert "Block" in repr_str

    def test_block_config_default(
        self, simple_block_class, mock_backend, mock_topology
    ):
        """Test that block uses default config when none provided."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        assert block.config is not None

    def test_block_has_definition(
        self, simple_block_class, mock_backend, mock_topology
    ):
        """Test that block has a definition property."""
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = simple_block_class(
            backend=mock_backend, name="TestBlock", parent=mock_system
        )

        assert block.definition is not None


class TestConfiglessBlock:
    """Tests for the ConfiglessBlock class."""

    def test_configless_block_creation(self, mock_topology):
        """Test creating a ConfiglessBlock."""
        from fly_ruler_core.core.block import ConfiglessBlock

        class SimpleBlock(ConfiglessBlock):
            """A simple block for testing."""

            pass

        mock_backend = MagicMock()
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        block = SimpleBlock(
            backend=mock_backend, name="SimpleBlock", parent=mock_system  # type: ignore
        )

        assert block.name == "SimpleBlock"

    def test_configless_block_no_config_param(self, mock_topology):
        """Test that ConfiglessBlock doesn't require config parameter."""
        from fly_ruler_core.core.block import ConfiglessBlock
        from fly_ruler_core.core.interface import BlockConfig

        class SimpleBlock(ConfiglessBlock):
            """A simple block for testing."""

            pass

        mock_backend = MagicMock()
        mock_system = MagicMock()
        mock_system.topology = mock_topology
        mock_system.id = MagicMock()

        # Should not raise an error
        block = SimpleBlock(
            backend=mock_backend, name="SimpleBlock", parent=mock_system  # type: ignore
        )

        assert block.config is not None
        assert block.Config == BlockConfig
