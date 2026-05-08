"""
Pytest configuration and fixtures for fly_ruler_core Python tests.
"""

# Mock the _core module before any imports
import sys
from unittest.mock import MagicMock

import pytest


class _MockIdType:
    """Base mock ID type for isinstance checks."""

    pass


class _SystemId(_MockIdType):
    """Mock SystemId type for isinstance checks."""

    pass


class _BlockId(_MockIdType):
    """Mock BlockId type for isinstance checks."""

    pass


class _PortId(_MockIdType):
    """Mock PortId type for isinstance checks."""

    pass


# Create mock for _core module
_mock_core = MagicMock()

# Set the ID types to our mock types (not MagicMock instances)
_mock_core.SystemId = _SystemId
_mock_core.BlockId = _BlockId
_mock_core.PortId = _PortId
_mock_core.PyTopology = MagicMock

sys.modules["fly_ruler_core._core"] = _mock_core


@pytest.fixture
def mock_topology():
    """Create a mock PyTopology object with proper ID type returns."""
    topo = MagicMock()
    # Set up root to return a proper SystemId instance
    topo.root = _SystemId()
    # Set up add_* methods to return proper ID instances
    topo.add_subsystem = MagicMock(return_value=_SystemId())
    topo.add_block = MagicMock(return_value=_BlockId())
    topo.add_input = MagicMock(return_value=_PortId())
    topo.add_output = MagicMock(return_value=_PortId())
    topo.add_state = MagicMock(return_value=_PortId())
    topo.add_discrete_state = MagicMock(return_value=_PortId())
    topo.add_param = MagicMock(return_value=_PortId())
    topo.connect = MagicMock(return_value=None)
    topo.expose_input = MagicMock(return_value=_PortId())
    topo.expose_output = MagicMock(return_value=_PortId())
    topo.get_system_path = MagicMock(return_value="")
    topo.get_block_path = MagicMock(return_value="")
    topo.get_port_path = MagicMock(return_value="")
    return topo


@pytest.fixture
def system_id_type():
    """Return the SystemId type for isinstance checks."""
    return _SystemId


@pytest.fixture
def block_id_type():
    """Return the BlockId type for isinstance checks."""
    return _BlockId


@pytest.fixture
def port_id_type():
    """Return the PortId type for isinstance checks."""
    return _PortId


@pytest.fixture
def mock_system_id():
    """Create a mock SystemId instance."""
    return _SystemId()


@pytest.fixture
def mock_block_id():
    """Create a mock BlockId instance."""
    return _BlockId()


@pytest.fixture
def mock_port_id():
    """Create a mock PortId instance."""
    return _PortId()


@pytest.fixture
def sample_dimension():
    """Sample dimension for testing."""
    return [1]


@pytest.fixture
def sample_dtype():
    """Sample dtype for testing."""
    return "Float"


@pytest.fixture
def sample_port_spec():
    """Sample port spec for testing."""
    from fly_ruler_core.core.interface import Dimension, InputSpec

    return InputSpec(
        name="test_input",
        dim=Dimension([1]),
        dtype="Float",
        description="Test input port",
        unit="",
    )
