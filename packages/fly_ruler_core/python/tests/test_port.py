"""
Unit tests for fly_ruler_core.core.port module.
"""

from unittest.mock import MagicMock

import pytest
from fly_ruler_core._core import PortId
from fly_ruler_core.core.interface import (
    DiscreteStateSpec,
    InputSpec,
    OutputSpec,
    ParamSpec,
    StateSpec,
    SystemProxySpec,
)
from fly_ruler_core.core.port import (
    DiscreteStatePort,
    InputPort,
    OutputPort,
    ParamPort,
    Port,
    StatePort,
    SystemProxyPort,
)


# Module-level fixtures
@pytest.fixture
def port_mock_topology():
    """Create a mock topology for port tests."""
    topo = MagicMock()
    topo.root = MagicMock()
    topo.add_input = MagicMock(return_value=PortId())
    topo.add_output = MagicMock(return_value=PortId())
    topo.add_state = MagicMock(return_value=PortId())
    topo.add_discrete_state = MagicMock(return_value=PortId())
    topo.add_param = MagicMock(return_value=PortId())
    topo.get_port_path = MagicMock(return_value="")
    return topo


@pytest.fixture
def port_mock_port_id():
    """Create a mock port id for port tests."""
    return PortId()


@pytest.fixture
def port_input_spec():
    """Create a sample InputSpec for port tests."""
    return InputSpec(
        name="test_input", dim=(1,), dtype="Float", description="Test input", unit="m"
    )


class TestPort:
    """Tests for the Port base class."""

    def test_init_port(self, port_mock_topology, port_mock_port_id, port_input_spec):
        """Test Port initialization."""
        port = Port(port_mock_topology, port_mock_port_id, port_input_spec)

        assert port.topology == port_mock_topology
        assert port.id == port_mock_port_id
        assert port.spec == port_input_spec

    def test_port_name_property(
        self, port_mock_topology, port_mock_port_id, port_input_spec
    ):
        """Test port name property."""
        port = Port(port_mock_topology, port_mock_port_id, port_input_spec)

        assert port.name == "test_input"

    def test_port_dim_property(
        self, port_mock_topology, port_mock_port_id, port_input_spec
    ):
        """Test port dimension property."""
        port = Port(port_mock_topology, port_mock_port_id, port_input_spec)

        assert port.dim == (1,)

    def test_port_dtype_property(
        self, port_mock_topology, port_mock_port_id, port_input_spec
    ):
        """Test port dtype property."""
        port = Port(port_mock_topology, port_mock_port_id, port_input_spec)

        assert port.dtype == "Float"

    def test_port_description_property(
        self, port_mock_topology, port_mock_port_id, port_input_spec
    ):
        """Test port description property."""
        port = Port(port_mock_topology, port_mock_port_id, port_input_spec)

        assert port.description == "Test input"

    def test_port_unit_property(
        self, port_mock_topology, port_mock_port_id, port_input_spec
    ):
        """Test port unit property."""
        port = Port(port_mock_topology, port_mock_port_id, port_input_spec)

        assert port.unit == "m"


class TestInputPort:
    """Tests for InputPort class."""

    def test_create_input_port(
        self, port_mock_topology, port_mock_port_id, port_input_spec
    ):
        """Test creating an InputPort."""
        port = InputPort(port_mock_topology, port_mock_port_id, port_input_spec)

        assert isinstance(port, Port)
        assert isinstance(port, InputPort)

    def test_input_port_is_input_spec(
        self, port_mock_topology, port_mock_port_id, port_input_spec
    ):
        """Test that InputPort has InputSpec."""
        port = InputPort(port_mock_topology, port_mock_port_id, port_input_spec)

        assert isinstance(port.spec, InputSpec)


class TestOutputPort:
    """Tests for OutputPort class."""

    def test_create_output_port(self, port_mock_topology, port_mock_port_id):
        """Test creating an OutputPort."""
        spec = OutputSpec(
            name="output", dim=(2,), dtype="Float", description="", unit=""
        )
        port = OutputPort(port_mock_topology, port_mock_port_id, spec)

        assert isinstance(port, Port)
        assert isinstance(port, OutputPort)

    def test_output_port_is_output_spec(self, port_mock_topology, port_mock_port_id):
        """Test that OutputPort has OutputSpec."""
        spec = OutputSpec(name="output", dim=(1,))
        port = OutputPort(port_mock_topology, port_mock_port_id, spec)

        assert isinstance(port.spec, OutputSpec)


class TestStatePort:
    """Tests for StatePort class."""

    def test_create_state_port(self, port_mock_topology, port_mock_port_id):
        """Test creating a StatePort."""
        spec = StateSpec(name="state", dim=(3,), manifold="Quaternion")
        port = StatePort(port_mock_topology, port_mock_port_id, spec)

        assert isinstance(port, Port)
        assert isinstance(port, StatePort)

    def test_state_port_manifold_property(self, port_mock_topology, port_mock_port_id):
        """Test StatePort manifold property."""
        spec = StateSpec(name="state", dim=(3,), manifold="Quaternion")
        port = StatePort(port_mock_topology, port_mock_port_id, spec)

        assert port.manifold == "Quaternion"

    def test_state_port_euclidean_manifold(self, port_mock_topology, port_mock_port_id):
        """Test StatePort with Euclidean manifold."""
        spec = StateSpec(name="position", dim=(3,), manifold="Euclidean")
        port = StatePort(port_mock_topology, port_mock_port_id, spec)

        assert port.manifold == "Euclidean"


class TestDiscreteStatePort:
    """Tests for DiscreteStatePort class."""

    def test_create_discrete_state_port(self, port_mock_topology, port_mock_port_id):
        """Test creating a DiscreteStatePort."""
        spec = DiscreteStateSpec(name="discrete", dim=(2,))
        port = DiscreteStatePort(port_mock_topology, port_mock_port_id, spec)

        assert isinstance(port, Port)
        assert isinstance(port, DiscreteStatePort)


class TestParamPort:
    """Tests for ParamPort class."""

    def test_create_param_port(self, port_mock_topology, port_mock_port_id):
        """Test creating a ParamPort."""
        spec = ParamSpec(name="gain", dim=(1,), unit="dB")
        port = ParamPort(port_mock_topology, port_mock_port_id, spec)

        assert isinstance(port, Port)
        assert isinstance(port, ParamPort)

    def test_param_port_unit(self, port_mock_topology, port_mock_port_id):
        """Test ParamPort unit property."""
        spec = ParamSpec(name="gain", dim=(1,), unit="dB")
        port = ParamPort(port_mock_topology, port_mock_port_id, spec)

        assert port.unit == "dB"


class TestSystemProxyPort:
    """Tests for SystemProxyPort class."""

    def test_create_proxy_port(self, port_mock_topology, port_mock_port_id):
        """Test creating a SystemProxyPort."""
        spec = SystemProxySpec(
            name="proxy_input", dim=(1,), target_port_path="Subsystem.block::input"
        )
        target_id = MagicMock()
        port = SystemProxyPort(port_mock_topology, port_mock_port_id, spec, target_id)

        assert isinstance(port, Port)
        assert isinstance(port, SystemProxyPort)

    def test_proxy_port_target_path(self, port_mock_topology, port_mock_port_id):
        """Test SystemProxyPort target_port_path property."""
        spec = SystemProxySpec(
            name="proxy_input", dim=(1,), target_port_path="Subsystem.block::input"
        )
        target_id = MagicMock()
        port = SystemProxyPort(port_mock_topology, port_mock_port_id, spec, target_id)

        assert port.target_port_path == "Subsystem.block::input"

    def test_proxy_port_target_id(self, port_mock_topology, port_mock_port_id):
        """Test SystemProxyPort target_port_id property."""
        spec = SystemProxySpec(name="proxy_input", dim=(1,), target_port_path="")
        target_id = MagicMock()
        port = SystemProxyPort(port_mock_topology, port_mock_port_id, spec, target_id)

        assert port.target_port_id is target_id
