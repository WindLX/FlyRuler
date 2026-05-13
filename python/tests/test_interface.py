"""
Unit tests for fly_ruler_core.interface module.
"""

from fly_ruler_core.core.interface import (
    BlockConfig,
    BlockDefinition,
    DiscreteStateSpec,
    InputSpec,
    OutputSpec,
    ParamSpec,
    PortSpecBase,
    StateSpec,
    SystemProxySpec,
)


class TestPortSpecBase:
    """Tests for PortSpecBase class."""

    def test_create_default(self) -> None:
        """Test creating a port spec with default values."""
        spec = PortSpecBase(name="test_port", dim=(1,))

        assert spec.name == "test_port"
        assert spec.dim == (1,)
        assert spec.dtype == "Float"
        assert spec.description == ""
        assert spec.unit == ""

    def test_create_with_all_fields(self) -> None:
        """Test creating a port spec with all fields."""
        spec = PortSpecBase(
            name="test_port",
            dim=(2, 3),
            dtype="Float",
            description="Test description",
            unit="m",
        )

        assert spec.name == "test_port"
        assert spec.dim == (2, 3)
        assert spec.dtype == "Float"
        assert spec.description == "Test description"
        assert spec.unit == "m"

    def test_create_bool_dtype(self) -> None:
        """Test creating a port spec with Bool dtype."""
        spec = PortSpecBase(name="test_port", dim=(1,), dtype="Bool")

        assert spec.dtype == "Bool"

    def test_dimension_from_list(self) -> None:
        """Test dimension is stored as tuple."""
        spec = PortSpecBase(name="test_port", dim=(1, 2, 3))

        assert spec.dim == (1, 2, 3)

    def test_model_dump(self) -> None:
        """Test that model_dump works correctly."""
        spec = PortSpecBase(
            name="test_port", dim=(1,), dtype="Float", description="Test", unit="m"
        )

        dumped = spec.model_dump()

        assert dumped["name"] == "test_port"
        assert dumped["dim"] == (1,)
        assert dumped["dtype"] == "Float"
        assert dumped["description"] == "Test"
        assert dumped["unit"] == "m"


class TestInputSpec:
    """Tests for InputSpec class."""

    def test_create_input_spec(self) -> None:
        """Test creating an InputSpec."""
        spec = InputSpec(name="input", dim=(1,))

        assert isinstance(spec, PortSpecBase)
        assert spec.name == "input"

    def test_input_spec_is_port_spec(self) -> None:
        """Test that InputSpec inherits from PortSpecBase."""
        spec = InputSpec(name="input", dim=(1,))

        assert isinstance(spec, PortSpecBase)


class TestOutputSpec:
    """Tests for OutputSpec class."""

    def test_create_output_spec(self) -> None:
        """Test creating an OutputSpec."""
        spec = OutputSpec(name="output", dim=(1,))

        assert isinstance(spec, PortSpecBase)
        assert spec.name == "output"


class TestStateSpec:
    """Tests for StateSpec class."""

    def test_create_state_spec_default_manifold(self) -> None:
        """Test creating a StateSpec with default manifold."""
        spec = StateSpec(name="state", dim=(3,))

        assert spec.manifold == "Euclidean"

    def test_create_state_spec_quaternion_manifold(self) -> None:
        """Test creating a StateSpec with Quaternion manifold."""
        spec = StateSpec(name="quaternion", dim=(4,), manifold="Quaternion")

        assert spec.manifold == "Quaternion"

    def test_create_state_spec_so3_manifold(self) -> None:
        """Test creating a StateSpec with SO3 manifold."""
        spec = StateSpec(name="rotation", dim=(9,), manifold="SO3")

        assert spec.manifold == "SO3"

    def test_create_state_spec_se3_manifold(self) -> None:
        """Test creating a StateSpec with SE3 manifold."""
        spec = StateSpec(name="pose", dim=(12,), manifold="SE3")

        assert spec.manifold == "SE3"


class TestDiscreteStateSpec:
    """Tests for DiscreteStateSpec class."""

    def test_create_discrete_state_spec(self) -> None:
        """Test creating a DiscreteStateSpec."""
        spec = DiscreteStateSpec(name="discrete", dim=(2,))

        assert isinstance(spec, PortSpecBase)
        assert spec.name == "discrete"
        assert spec.dim == (2,)


class TestParamSpec:
    """Tests for ParamSpec class."""

    def test_create_param_spec(self) -> None:
        """Test creating a ParamSpec."""
        spec = ParamSpec(name="gain", dim=(1,), unit="")

        assert isinstance(spec, PortSpecBase)
        assert spec.name == "gain"
        assert spec.default is None

    def test_create_param_spec_with_default(self) -> None:
        """Test creating a ParamSpec with a default value."""
        spec = ParamSpec(name="gain", dim=(1,), default=[2.0])

        assert spec.default == [2.0]


class TestSystemProxySpec:
    """Tests for SystemProxySpec class."""

    def test_create_proxy_spec(self) -> None:
        """Test creating a SystemProxySpec."""
        spec = SystemProxySpec(
            name="proxy", dim=(1,), target_port_path="Subsystem.block::output"
        )

        assert isinstance(spec, PortSpecBase)
        assert spec.name == "proxy"
        assert spec.target_port_path == "Subsystem.block::output"

    def test_from_target_port(self) -> None:
        """Test creating SystemProxySpec from another spec."""
        input_spec = InputSpec(
            name="inner_port",
            dim=(1,),
            dtype="Float",
            description="Inner port",
            unit="m",
        )

        proxy_spec = SystemProxySpec.from_target_port(
            input_spec, "Subsystem.block::inner_port"
        )

        assert proxy_spec.name == "inner_port"
        assert proxy_spec.dim == (1,)
        assert proxy_spec.dtype == "Float"
        assert proxy_spec.description == "Inner port"
        assert proxy_spec.unit == "m"
        assert proxy_spec.target_port_path == "Subsystem.block::inner_port"


class TestBlockConfig:
    """Tests for BlockConfig class."""

    def test_create_empty_config(self) -> None:
        """Test creating an empty BlockConfig."""
        config = BlockConfig()

        assert config is not None

    def test_config_with_custom_fields(self) -> None:
        class CustomConfig(BlockConfig):
            gain: float = 1.0
            enabled: bool = False

        config = CustomConfig(gain=2.5, enabled=True)

        assert config.gain == 2.5
        assert config.enabled is True


class TestBlockDefinition:
    """Tests for BlockDefinition class."""

    def test_empty_definition(self) -> None:
        """Test creating an empty BlockDefinition."""
        definition = BlockDefinition()

        assert definition.inputs == {}
        assert definition.outputs == {}
        assert definition.states == {}
        assert definition.discrete_states == {}
        assert definition.params == {}

    def test_declare_input(self) -> None:
        """Test declaring an input."""
        definition = BlockDefinition()
        result = definition.declare_input("input1", dim=(1,))

        assert "input1" in definition.inputs
        assert definition.inputs["input1"].name == "input1"
        assert definition.inputs["input1"].dim == (1,)
        # Method chaining
        assert result is definition

    def test_declare_output(self) -> None:
        """Test declaring an output."""
        definition = BlockDefinition()
        result = definition.declare_output("output1", dim=(2,))

        assert "output1" in definition.outputs
        assert result is definition

    def test_declare_state(self) -> None:
        """Test declaring a state."""
        definition = BlockDefinition()
        result = definition.declare_state("state1", dim=(3,), manifold="Quaternion")

        assert "state1" in definition.states
        assert definition.states["state1"].manifold == "Quaternion"
        assert result is definition

    def test_declare_discrete_state(self) -> None:
        """Test declaring a discrete state."""
        definition = BlockDefinition()
        result = definition.declare_discrete_state("dstate1", dim=(2,))

        assert "dstate1" in definition.discrete_states
        assert result is definition

    def test_declare_param(self) -> None:
        """Test declaring a param."""
        definition = BlockDefinition()
        result = definition.declare_param("param1", dim=(1,), unit="m/s", default=[1.5])

        assert "param1" in definition.params
        assert definition.params["param1"].unit == "m/s"
        assert definition.params["param1"].default == [1.5]
        assert result is definition

    def test_declare_multiple_ports(self) -> None:
        """Test declaring multiple ports of different types."""
        definition = BlockDefinition()
        definition.declare_input("in1", dim=(1,))
        definition.declare_output("out1", dim=(1,))
        definition.declare_state("state1", dim=(3,))
        definition.declare_discrete_state("dstate1", dim=(1,))
        definition.declare_param("param1", dim=(1,))

        assert len(definition.inputs) == 1
        assert len(definition.outputs) == 1
        assert len(definition.states) == 1
        assert len(definition.discrete_states) == 1
        assert len(definition.params) == 1

    def test_doc_property_empty(self) -> None:
        """Test doc property with empty definition."""
        definition = BlockDefinition()
        doc = definition.doc

        assert "Block Definition:" in doc
        # No sections for empty definition
        assert "Inputs:" not in doc

    def test_doc_property_with_ports(self) -> None:
        """Test doc property with declared ports."""
        definition = BlockDefinition()
        definition.declare_input("input1", dim=(1,), desc="Test input")
        definition.declare_output("output1", dim=(1,), desc="Test output")

        doc = definition.doc

        assert "Inputs:" in doc
        assert "Outputs:" in doc
        assert "input1" in doc
        assert "output1" in doc

    def test_doc_property_with_states(self) -> None:
        """Test doc property with states."""
        definition = BlockDefinition()
        definition.declare_state(
            "attitude", dim=(4,), manifold="Quaternion", desc="Quaternion attitude"
        )

        doc = definition.doc

        assert "States:" in doc
        assert "attitude" in doc
        assert "Quaternion" in doc

    def test_model_dump(self) -> None:
        """Test that model_dump works correctly."""
        definition = BlockDefinition()
        definition.declare_input("input1", dim=(1,))

        dumped = definition.model_dump()

        assert "inputs" in dumped
        assert "input1" in dumped["inputs"]
