"""
Unit tests for fly_ruler_core.serializers.schema module.
"""

import json

from fly_ruler_core.serializers.schema import (
    BlockSchema,
    ConnectionSchema,
    InterfaceAliasSchema,
    SystemSchema,
)


class TestConnectionSchema:
    """Tests for ConnectionSchema."""

    def test_create_connection(self) -> None:
        data = ConnectionSchema(src="block1::output", dst="block2::input")

        assert data.src == "block1::output"
        assert data.dst == "block2::input"

    def test_connection_json_serialization(self) -> None:
        data = ConnectionSchema(src="source::output", dst="dest::input")

        json_str = data.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["src"] == "source::output"
        assert parsed["dst"] == "dest::input"

    def test_connection_nested_path(self) -> None:
        data = ConnectionSchema(
            src="subsys.block::output", dst="other_subsys.block::input"
        )

        assert "::" in data.src
        assert "::" in data.dst
        assert "." in data.src


class TestBlockSchema:
    """Tests for BlockSchema."""

    def test_create_block(self) -> None:
        data = BlockSchema(name="Gain", type_id="Gain", config={"gain": 2.5})

        assert data.name == "Gain"
        assert data.type_id == "Gain"
        assert data.config == {"gain": 2.5}
        assert data.definition == {}

    def test_block_with_definition(self) -> None:
        definition = {
            "inputs": {
                "in": {
                    "name": "in",
                    "dim": [1],
                    "dtype": "Float",
                    "description": "Input",
                    "unit": "",
                }
            },
            "outputs": {},
            "states": {},
            "discrete_states": {},
            "params": {},
        }
        data = BlockSchema(name="Block", type_id="Block", definition=definition)

        assert "inputs" in data.definition
        assert "in" in data.definition["inputs"]
        assert data.definition["inputs"]["in"]["dim"] == [1]

    def test_block_json_serialization(self) -> None:
        data = BlockSchema(name="Block", type_id="Gain", config={"gain": 2.5})

        json_str = data.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["name"] == "Block"
        assert parsed["type_id"] == "Gain"
        assert parsed["config"]["gain"] == 2.5

    def test_block_default_values(self) -> None:
        data = BlockSchema(name="Block", type_id="Integrator")

        assert data.config == {}
        assert data.definition == {}


class TestInterfaceAliasSchema:
    """Tests for InterfaceAliasSchema."""

    def test_create_interface_alias(self) -> None:
        data = InterfaceAliasSchema(
            name="attitude", port_paths=["IMU::q", "IMU::omega"]
        )

        assert data.name == "attitude"
        assert data.port_paths == ["IMU::q", "IMU::omega"]

    def test_interface_alias_default_values(self) -> None:
        data = InterfaceAliasSchema(name="position")

        assert data.name == "position"
        assert data.port_paths == []

    def test_interface_alias_json_serialization(self) -> None:
        data = InterfaceAliasSchema(
            name="control_inputs",
            port_paths=["Controller::thrust", "Controller::torque"],
        )

        json_str = data.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["name"] == "control_inputs"
        assert parsed["port_paths"] == ["Controller::thrust", "Controller::torque"]


class TestSystemSchema:
    """Tests for SystemSchema."""

    def test_create_empty_system(self) -> None:
        data = SystemSchema(name="TestSystem")

        assert data.name == "TestSystem"
        assert data.subsystems == []
        assert data.blocks == []
        assert data.connections == []
        assert data.exposed_inputs == []
        assert data.exposed_outputs == []
        assert data.interface_aliases == []

    def test_system_with_blocks(self) -> None:
        block = BlockSchema(name="Block", type_id="Gain", config={"gain": 2.0})
        data = SystemSchema(name="Test", blocks=[block])

        assert len(data.blocks) == 1
        assert data.blocks[0].name == "Block"

    def test_system_with_subsystems(self) -> None:
        subsys = SystemSchema(name="Subsystem")
        data = SystemSchema(name="Root", subsystems=[subsys])

        assert len(data.subsystems) == 1
        assert data.subsystems[0].name == "Subsystem"

    def test_system_with_connections(self) -> None:
        conn = ConnectionSchema(src="b1::output", dst="b2::input")
        data = SystemSchema(name="Test", connections=[conn])

        assert len(data.connections) == 1
        assert data.connections[0].src == "b1::output"

    def test_system_with_exposed_ports(self) -> None:
        data = SystemSchema(
            name="Test",
            exposed_inputs=[
                {
                    "name": "in",
                    "dim": [1],
                    "dtype": "Float",
                    "description": "",
                    "unit": "",
                    "target_port_path": "block::input",
                }
            ],
            exposed_outputs=[
                {
                    "name": "out",
                    "dim": [1],
                    "dtype": "Float",
                    "description": "",
                    "unit": "",
                    "target_port_path": "block::output",
                }
            ],
        )

        assert len(data.exposed_inputs) == 1
        assert len(data.exposed_outputs) == 1

    def test_system_with_interface_aliases(self) -> None:
        data = SystemSchema(
            name="Test",
            interface_aliases=[
                InterfaceAliasSchema(
                    name="attitude", port_paths=["IMU::q", "IMU::omega"]
                ),
                InterfaceAliasSchema(name="position", port_paths=["GPS::pos"]),
            ],
        )

        assert len(data.interface_aliases) == 2
        assert data.interface_aliases[0].name == "attitude"
        assert data.interface_aliases[0].port_paths == ["IMU::q", "IMU::omega"]
        assert data.interface_aliases[1].name == "position"
        assert data.interface_aliases[1].port_paths == ["GPS::pos"]

    def test_system_json_serialization(self) -> None:
        data = SystemSchema(
            name="Test",
            blocks=[BlockSchema(name="B1", type_id="Gain", config={})],
            connections=[ConnectionSchema(src="B1::output", dst="B2::input")],
        )

        json_str = data.model_dump_json()
        parsed = json.loads(json_str)

        assert parsed["name"] == "Test"
        assert len(parsed["blocks"]) == 1
        assert len(parsed["connections"]) == 1
        assert parsed["connections"][0]["src"] == "B1::output"

    def test_system_json_deserialization(self) -> None:
        json_str = """{
            "name": "TestSystem",
            "subsystems": [],
            "blocks": [],
            "connections": [],
            "exposed_inputs": [],
            "exposed_outputs": []
        }"""

        data = SystemSchema.model_validate_json(json_str)
        assert data.name == "TestSystem"

    def test_nested_subsystems_roundtrip(self) -> None:
        inner = SystemSchema(name="Inner")
        outer = SystemSchema(name="Outer", subsystems=[inner])

        json_str = outer.model_dump_json()
        restored = SystemSchema.model_validate_json(json_str)

        assert restored.name == "Outer"
        assert len(restored.subsystems) == 1
        assert restored.subsystems[0].name == "Inner"

    def test_to_json(self) -> None:
        data = SystemSchema(name="Test")
        json_str = data.to_json(indent=2)

        assert "Test" in json_str


class TestSchemaIntegration:
    """Integration tests for schema modules."""

    def test_full_system_roundtrip(self) -> None:
        inner_block = BlockSchema(
            name="InnerBlock",
            type_id="Gain",
            config={"gain": 1.0},
            definition={
                "inputs": {},
                "outputs": {
                    "out": {
                        "name": "out",
                        "dim": [1],
                        "dtype": "Float",
                        "description": "",
                        "unit": "",
                    }
                },
                "states": {},
                "discrete_states": {},
                "params": {},
            },
        )
        inner_system = SystemSchema(name="InnerSystem", blocks=[inner_block])
        outer_block = BlockSchema(name="OuterBlock", type_id="Integrator")
        connection = ConnectionSchema(
            src="OuterBlock::output",
            dst="InnerSystem.InnerBlock::input",
        )
        exposed_in = {
            "name": "input",
            "dim": [1],
            "dtype": "Float",
            "description": "",
            "unit": "",
            "target_port_path": "OuterBlock::input",
        }
        exposed_out = {
            "name": "output",
            "dim": [1],
            "dtype": "Float",
            "description": "",
            "unit": "",
            "target_port_path": "InnerSystem.InnerBlock::output",
        }
        alias = InterfaceAliasSchema(
            name="control",
            port_paths=["OuterBlock::input", "InnerSystem.InnerBlock::output"],
        )

        full_system = SystemSchema(
            name="FullSystem",
            blocks=[outer_block],
            subsystems=[inner_system],
            connections=[connection],
            exposed_inputs=[exposed_in],
            exposed_outputs=[exposed_out],
            interface_aliases=[alias],
        )

        json_str = full_system.model_dump_json()
        restored = SystemSchema.model_validate_json(json_str)

        assert restored.name == "FullSystem"
        assert len(restored.blocks) == 1
        assert len(restored.subsystems) == 1
        assert len(restored.connections) == 1
        assert len(restored.exposed_inputs) == 1
        assert len(restored.exposed_outputs) == 1
        assert len(restored.interface_aliases) == 1
        assert restored.interface_aliases[0].name == "control"
