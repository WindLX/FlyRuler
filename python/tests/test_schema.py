"""
Unit tests for fly_ruler_core.serializers.schema module.
"""

import json

from fly_ruler_core.serializers.schema import (
    BlockData,
    ConnectionData,
    ExposedPortData,
    PortRef,
    SystemData,
)


class TestPortRef:
    """Tests for PortRef type/string."""

    def test_port_ref_format_block_port(self) -> None:
        """Test PortRef format for block:port."""
        ref = PortRef(path="block_name::port_name")

        owner_path, port_name = ref.split()
        assert owner_path == "block_name"
        assert port_name == "port_name"

    def test_port_ref_format_nested(self) -> None:
        """Test PortRef format for nested path."""
        ref = PortRef(path="subsystem.block::port")

        owner_path, port_name = ref.split()
        assert owner_path == "subsystem.block"
        assert port_name == "port"

    def test_port_ref_format_simple(self) -> None:
        """Test PortRef format for simple path."""
        ref = PortRef(path="block::output")

        owner_path, port_name = ref.split()
        assert owner_path == "block"
        assert port_name == "output"

    def test_port_ref_path_property(self) -> None:
        """Test PortRef path property."""
        ref = PortRef(path="test::port")

        assert ref.path == "test::port"


class TestSystemData:
    """Tests for SystemData schema."""

    def test_create_system_data(self) -> None:
        """Test creating a SystemData."""
        data = SystemData(name="TestSystem")

        assert data.name == "TestSystem"
        assert data.subsystems == []
        assert data.blocks == []
        assert data.connections == []
        assert data.exposed_inputs == []
        assert data.exposed_outputs == []

    def test_system_data_with_subsystems(self) -> None:
        """Test SystemData with subsystems."""
        subsys = SystemData(name="Subsystem")

        data = SystemData(name="RootSystem", subsystems=[subsys])

        assert len(data.subsystems) == 1
        assert data.subsystems[0].name == "Subsystem"

    def test_system_data_with_blocks(self) -> None:
        """Test SystemData with blocks."""
        block = BlockData(name="TestBlock", type_id="Gain", config={"gain": 2.0})

        data = SystemData(name="TestSystem", blocks=[block])

        assert len(data.blocks) == 1
        assert data.blocks[0].name == "TestBlock"

    def test_system_data_with_connections(self) -> None:
        """Test SystemData with connections."""
        conn = ConnectionData(
            src=PortRef(path="block1::output"), dst=PortRef(path="block2::input")
        )

        data = SystemData(name="TestSystem", connections=[conn])

        assert len(data.connections) == 1
        assert data.connections[0].src.path == "block1::output"
        assert data.connections[0].dst.path == "block2::input"

    def test_system_data_with_exposed_ports(self) -> None:
        """Test SystemData with exposed ports."""
        exposed_in = ExposedPortData(name="input", target=PortRef(path="block::input"))
        exposed_out = ExposedPortData(
            name="output", target=PortRef(path="block::output")
        )

        data = SystemData(
            name="TestSystem",
            exposed_inputs=[exposed_in],
            exposed_outputs=[exposed_out],
        )

        assert len(data.exposed_inputs) == 1
        assert len(data.exposed_outputs) == 1

    def test_system_data_json_serialization(self) -> None:
        """Test SystemData JSON serialization."""
        data = SystemData(
            name="TestSystem",
            blocks=[BlockData(name="Block1", type_id="Gain", config={})],
            connections=[
                ConnectionData(
                    src=PortRef(path="Block1::output"),
                    dst=PortRef(path="Block2::input"),
                )
            ],
        )

        json_str = data.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["name"] == "TestSystem"
        assert len(parsed["blocks"]) == 1
        assert len(parsed["connections"]) == 1

    def test_system_data_json_deserialization(self) -> None:
        """Test SystemData JSON deserialization."""
        json_str = '{"name": "TestSystem", "subsystems": [], "blocks": [], \
            "connections": [], "exposed_inputs": [], "exposed_outputs": [],\
                "ui_data": {}}'

        data = SystemData.model_validate_json(json_str)

        assert data.name == "TestSystem"

    def test_system_data_nested_roundtrip(self) -> None:
        """Test nested SystemData roundtrip."""
        inner = SystemData(name="Inner")
        outer = SystemData(name="Outer", subsystems=[inner])

        json_str = outer.model_dump_json()
        restored = SystemData.model_validate_json(json_str)

        assert restored.name == "Outer"
        assert len(restored.subsystems) == 1
        assert restored.subsystems[0].name == "Inner"


class TestBlockData:
    """Tests for BlockData schema."""

    def test_create_block_data(self) -> None:
        """Test creating a BlockData."""
        data = BlockData(name="TestBlock", type_id="Gain", config={"gain": 1.0})

        assert data.name == "TestBlock"
        assert data.type_id == "Gain"
        assert data.config == {"gain": 1.0}

    def test_block_data_default_values(self) -> None:
        """Test BlockData default values."""
        data = BlockData(name="TestBlock", type_id="Integrator")

        assert data.is_direct_feedthrough is True
        assert data.config == {}
        assert data.ui_data == {}

    def test_block_data_with_ui_data(self) -> None:
        """Test BlockData with UI data."""
        ui_data = {"position": {"x": 100, "y": 200}}
        data = BlockData(name="TestBlock", type_id="Gain", ui_data=ui_data)

        assert data.ui_data == ui_data

    def test_block_data_json_serialization(self) -> None:
        """Test BlockData JSON serialization."""
        data = BlockData(name="TestBlock", type_id="Gain", config={"gain": 2.5})

        json_str = data.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["name"] == "TestBlock"
        assert parsed["type_id"] == "Gain"
        assert parsed["config"]["gain"] == 2.5


class TestConnectionData:
    """Tests for ConnectionData schema."""

    def test_create_connection_data(self) -> None:
        """Test creating a ConnectionData."""
        data = ConnectionData(
            src=PortRef(path="block1::output"), dst=PortRef(path="block2::input")
        )

        assert data.src.path == "block1::output"
        assert data.dst.path == "block2::input"

    def test_connection_data_reverse_direction(self) -> None:
        """Test ConnectionData with reverse direction."""
        data = ConnectionData(
            src=PortRef(path="output_block::out"), dst=PortRef(path="input_block::in")
        )

        assert "output_block" in data.src.path
        assert "input_block" in data.dst.path

    def test_connection_data_json_serialization(self) -> None:
        """Test ConnectionData JSON serialization."""
        data = ConnectionData(
            src=PortRef(path="source::output"), dst=PortRef(path="dest::input")
        )

        json_str = data.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["src"]["path"] == "source::output"
        assert parsed["dst"]["path"] == "dest::input"


class TestExposedPortData:
    """Tests for ExposedPortData schema."""

    def test_create_exposed_port_data(self) -> None:
        """Test creating an ExposedPortData."""
        data = ExposedPortData(name="system_input", target=PortRef(path="block::input"))

        assert data.name == "system_input"
        assert data.target.path == "block::input"

    def test_exposed_port_data_output(self) -> None:
        """Test ExposedPortData for output."""
        data = ExposedPortData(
            name="system_output", target=PortRef(path="block::output")
        )

        assert data.name == "system_output"
        assert data.target.path == "block::output"

    def test_exposed_port_data_nested_target(self) -> None:
        """Test ExposedPortData with nested target."""
        data = ExposedPortData(
            name="nested_input", target=PortRef(path="subsystem.block::input")
        )

        assert data.target.path == "subsystem.block::input"


class TestSchemaIntegration:
    """Integration tests for schema modules."""

    def test_full_system_roundtrip(self) -> None:
        """Test full SystemData roundtrip serialization."""
        # Create a complete system structure
        inner_block = BlockData(name="InnerBlock", type_id="Gain", config={"gain": 1.0})

        inner_system = SystemData(name="InnerSystem", blocks=[inner_block])

        outer_block = BlockData(name="OuterBlock", type_id="Integrator")

        connection = ConnectionData(
            src=PortRef(path="OuterBlock::output"),
            dst=PortRef(path="InnerSystem.InnerBlock::input"),
        )

        exposed_in = ExposedPortData(
            name="input", target=PortRef(path="OuterBlock::input")
        )

        exposed_out = ExposedPortData(
            name="output", target=PortRef(path="InnerSystem.InnerBlock::output")
        )

        full_system = SystemData(
            name="FullSystem",
            blocks=[outer_block],
            subsystems=[inner_system],
            connections=[connection],
            exposed_inputs=[exposed_in],
            exposed_outputs=[exposed_out],
        )

        # Roundtrip
        json_str = full_system.model_dump_json()
        restored = SystemData.model_validate_json(json_str)

        assert restored.name == "FullSystem"
        assert len(restored.blocks) == 1
        assert len(restored.subsystems) == 1
        assert len(restored.connections) == 1
        assert len(restored.exposed_inputs) == 1
        assert len(restored.exposed_outputs) == 1
