"""
Unit tests for fly_ruler_core.core.port module.

使用真实的 PyTopology 和 PortId 进行测试。
"""

import pytest
from fly_ruler_core._core import BlockId, PortId, PyTopology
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


# Module-level fixtures using real objects
@pytest.fixture
def port_topology() -> PyTopology:
    """Create a real PyTopology for port tests."""
    return PyTopology()


@pytest.fixture
def port_block_id(port_topology: PyTopology) -> BlockId:
    """Add a block to the topology for port tests."""
    return port_topology.add_block(port_topology.root, "port_test_block", False)


@pytest.fixture
def port_id(port_topology: PyTopology, port_block_id: BlockId) -> PortId:
    """Create a real PortId via the topology."""
    return port_topology.add_input(port_block_id, "test_port", [1], "Float", "", "")


@pytest.fixture
def port_input_spec() -> InputSpec:
    """Create a sample InputSpec for port tests."""
    return InputSpec(
        name="test_input", dim=(1,), dtype="Float", description="Test input", unit="m"
    )


class TestPort:
    """Tests for the Port base class."""

    def test_init_port(
        self, port_topology: PyTopology, port_id: PortId, port_input_spec: InputSpec
    ) -> None:
        """Test Port initialization."""
        port = Port(port_topology, port_id, port_input_spec)

        assert port.topology is port_topology
        assert port.id == port_id
        assert port.spec == port_input_spec

    def test_port_name_property(
        self, port_topology: PyTopology, port_id: PortId, port_input_spec: InputSpec
    ) -> None:
        """Test port name property."""
        port = Port(port_topology, port_id, port_input_spec)

        assert port.name == "test_input"

    def test_port_dim_property(
        self, port_topology: PyTopology, port_id: PortId, port_input_spec: InputSpec
    ) -> None:
        """Test port dimension property."""
        port = Port(port_topology, port_id, port_input_spec)

        assert port.dim == (1,)

    def test_port_dtype_property(
        self, port_topology: PyTopology, port_id: PortId, port_input_spec: InputSpec
    ) -> None:
        """Test port dtype property."""
        port = Port(port_topology, port_id, port_input_spec)

        assert port.dtype == "Float"

    def test_port_description_property(
        self, port_topology: PyTopology, port_id: PortId, port_input_spec: InputSpec
    ) -> None:
        """Test port description property."""
        port = Port(port_topology, port_id, port_input_spec)

        assert port.description == "Test input"

    def test_port_unit_property(
        self, port_topology: PyTopology, port_id: PortId, port_input_spec: InputSpec
    ) -> None:
        """Test port unit property."""
        port = Port(port_topology, port_id, port_input_spec)

        assert port.unit == "m"


class TestInputPort:
    """Tests for InputPort class."""

    def test_create_input_port(
        self, port_topology: PyTopology, port_id: PortId, port_input_spec: InputSpec
    ) -> None:
        """Test creating an InputPort."""
        port = InputPort(port_topology, port_id, port_input_spec)

        assert isinstance(port, Port)
        assert isinstance(port, InputPort)

    def test_input_port_is_input_spec(
        self, port_topology: PyTopology, port_id: PortId, port_input_spec: InputSpec
    ) -> None:
        """Test that InputPort has InputSpec."""
        port = InputPort(port_topology, port_id, port_input_spec)

        assert isinstance(port.spec, InputSpec)


class TestOutputPort:
    """Tests for OutputPort class."""

    def test_create_output_port(
        self, port_topology: PyTopology, port_id: PortId
    ) -> None:
        """Test creating an OutputPort."""
        spec = OutputSpec(
            name="output", dim=(2,), dtype="Float", description="", unit=""
        )
        port = OutputPort(port_topology, port_id, spec)

        assert isinstance(port, Port)
        assert isinstance(port, OutputPort)

    def test_output_port_is_output_spec(
        self, port_topology: PyTopology, port_id: PortId
    ) -> None:
        """Test that OutputPort has OutputSpec."""
        spec = OutputSpec(name="output", dim=(1,))
        port = OutputPort(port_topology, port_id, spec)

        assert isinstance(port.spec, OutputSpec)


class TestStatePort:
    """Tests for StatePort class."""

    def test_create_state_port(
        self, port_topology: PyTopology, port_id: PortId
    ) -> None:
        """Test creating a StatePort."""
        spec = StateSpec(name="state", dim=(3,), manifold="Quaternion")
        port = StatePort(port_topology, port_id, spec)

        assert isinstance(port, Port)
        assert isinstance(port, StatePort)

    def test_state_port_manifold_property(
        self, port_topology: PyTopology, port_id: PortId
    ) -> None:
        """Test StatePort manifold property."""
        spec = StateSpec(name="state", dim=(3,), manifold="Quaternion")
        port = StatePort(port_topology, port_id, spec)

        assert port.manifold == "Quaternion"

    def test_state_port_euclidean_manifold(
        self, port_topology: PyTopology, port_id: PortId
    ) -> None:
        """Test StatePort with Euclidean manifold."""
        spec = StateSpec(name="position", dim=(3,), manifold="Euclidean")
        port = StatePort(port_topology, port_id, spec)

        assert port.manifold == "Euclidean"


class TestDiscreteStatePort:
    """Tests for DiscreteStatePort class."""

    def test_create_discrete_state_port(
        self, port_topology: PyTopology, port_id: PortId
    ) -> None:
        """Test creating a DiscreteStatePort."""
        spec = DiscreteStateSpec(name="discrete", dim=(2,))
        port = DiscreteStatePort(port_topology, port_id, spec)

        assert isinstance(port, Port)
        assert isinstance(port, DiscreteStatePort)


class TestParamPort:
    """Tests for ParamPort class."""

    def test_create_param_port(
        self, port_topology: PyTopology, port_id: PortId
    ) -> None:
        """Test creating a ParamPort."""
        spec = ParamSpec(name="gain", dim=(1,), unit="dB")
        port = ParamPort(port_topology, port_id, spec)

        assert isinstance(port, Port)
        assert isinstance(port, ParamPort)

    def test_param_port_unit(self, port_topology: PyTopology, port_id: PortId) -> None:
        """Test ParamPort unit property."""
        spec = ParamSpec(name="gain", dim=(1,), unit="dB")
        port = ParamPort(port_topology, port_id, spec)

        assert port.unit == "dB"


class TestSystemProxyPort:
    """Tests for SystemProxyPort class."""

    def test_create_proxy_port(
        self, port_topology: PyTopology, port_id: PortId
    ) -> None:
        """Test creating a SystemProxyPort."""
        spec = SystemProxySpec(
            name="proxy_input", dim=(1,), target_port_path="Subsystem.block::input"
        )
        target_id = port_topology.add_input(
            port_topology.add_block(port_topology.root, "target_block", False),
            "target_in",
            [1],
            "Float",
            "",
            "",
        )
        port = SystemProxyPort(port_topology, port_id, spec, target_id)

        assert isinstance(port, Port)
        assert isinstance(port, SystemProxyPort)

    def test_proxy_port_target_path(
        self, port_topology: PyTopology, port_id: PortId
    ) -> None:
        """Test SystemProxyPort target_port_path property."""
        spec = SystemProxySpec(
            name="proxy_input", dim=(1,), target_port_path="Subsystem.block::input"
        )
        target_id = port_topology.add_input(
            port_topology.add_block(port_topology.root, "target_block", False),
            "target_in",
            [1],
            "Float",
            "",
            "",
        )
        port = SystemProxyPort(port_topology, port_id, spec, target_id)

        assert port.target_port_path == "Subsystem.block::input"

    def test_proxy_port_target_id(
        self, port_topology: PyTopology, port_id: PortId
    ) -> None:
        """Test SystemProxyPort target_port_id property."""
        spec = SystemProxySpec(name="proxy_input", dim=(1,), target_port_path="")
        target_id = port_topology.add_input(
            port_topology.add_block(port_topology.root, "target_block", False),
            "target_in",
            [1],
            "Float",
            "",
            "",
        )
        port = SystemProxyPort(port_topology, port_id, spec, target_id)

        assert port.target_port_id == target_id
