"""
Integration tests for serialization roundtrip.
"""

from fly_ruler_core.serializers.schema import (
    BlockData,
    ConnectionData,
    ExposedPortData,
    PortRef,
    SystemData,
)


class TestSerializationRoundtrip:
    """Integration tests for serialization roundtrip."""

    def test_empty_system_roundtrip(self) -> None:
        """Test empty system roundtrip serialization."""
        original = SystemData(name="EmptySystem")

        json_str = original.model_dump_json()
        restored = SystemData.model_validate_json(json_str)

        assert restored.name == original.name
        assert restored.subsystems == []
        assert restored.blocks == []
        assert restored.connections == []
        assert restored.exposed_inputs == []
        assert restored.exposed_outputs == []

    def test_single_block_roundtrip(self) -> None:
        """Test system with single block roundtrip."""
        block = BlockData(
            name="GainBlock",
            type_id="fly_ruler_std.blocks.Gain",
            config={"gain": 2.5},
        )
        original = SystemData(name="SingleBlockSystem", blocks=[block])

        json_str = original.model_dump_json()
        restored = SystemData.model_validate_json(json_str)

        assert len(restored.blocks) == 1
        assert restored.blocks[0].name == "GainBlock"
        assert restored.blocks[0].type_id == "fly_ruler_std.blocks.Gain"
        assert restored.blocks[0].config == {"gain": 2.5}

    def test_multiple_blocks_with_connections_roundtrip(self) -> None:
        """Test system with multiple blocks and connections roundtrip."""
        source = BlockData(name="Source", type_id="Source", config={})
        gain = BlockData(name="Gain", type_id="Gain", config={"gain": 1.0})
        sink = BlockData(name="Sink", type_id="Sink", config={})

        connections = [
            ConnectionData(
                src=PortRef(path="Source::output"),
                dst=PortRef(path="Gain::input"),
            ),
            ConnectionData(
                src=PortRef(path="Gain::output"),
                dst=PortRef(path="Sink::input"),
            ),
        ]

        original = SystemData(
            name="ChainedSystem",
            blocks=[source, gain, sink],
            connections=connections,
        )

        json_str = original.model_dump_json()
        restored = SystemData.model_validate_json(json_str)

        assert len(restored.blocks) == 3
        assert len(restored.connections) == 2
        assert restored.connections[0].src.path == "Source::output"
        assert restored.connections[1].dst.path == "Sink::input"

    def test_nested_subsystems_roundtrip(self) -> None:
        """Test deeply nested subsystems roundtrip."""
        level3 = SystemData(
            name="Level3",
            blocks=[BlockData(name="InnerBlock", type_id="Constant", config={})],
        )
        level2 = SystemData(name="Level2", subsystems=[level3])
        level1 = SystemData(name="Level1", subsystems=[level2])
        root = SystemData(name="Root", subsystems=[level1])

        json_str = root.model_dump_json()
        restored = SystemData.model_validate_json(json_str)

        assert restored.name == "Root"
        assert len(restored.subsystems) == 1
        assert restored.subsystems[0].name == "Level1"
        assert len(restored.subsystems[0].subsystems) == 1
        assert restored.subsystems[0].subsystems[0].name == "Level2"
        assert len(restored.subsystems[0].subsystems[0].subsystems) == 1
        assert restored.subsystems[0].subsystems[0].subsystems[0].name == "Level3"
        assert len(restored.subsystems[0].subsystems[0].subsystems[0].blocks) == 1

    def test_exposed_ports_roundtrip(self) -> None:
        """Test system with exposed ports roundtrip."""
        block = BlockData(name="Processor", type_id="Processor", config={})
        exposed_input = ExposedPortData(
            name="system_input",
            target=PortRef(path="Processor::input"),
        )
        exposed_output = ExposedPortData(
            name="system_output",
            target=PortRef(path="Processor::output"),
        )

        original = SystemData(
            name="ExposedPortSystem",
            blocks=[block],
            exposed_inputs=[exposed_input],
            exposed_outputs=[exposed_output],
        )

        json_str = original.model_dump_json()
        restored = SystemData.model_validate_json(json_str)

        assert len(restored.exposed_inputs) == 1
        assert len(restored.exposed_outputs) == 1
        assert restored.exposed_inputs[0].name == "system_input"
        assert restored.exposed_inputs[0].target.path == "Processor::input"
        assert restored.exposed_outputs[0].name == "system_output"
        assert restored.exposed_outputs[0].target.path == "Processor::output"

    def test_complex_config_roundtrip(self) -> None:
        """Test block with complex nested config roundtrip."""
        block = BlockData(
            name="ComplexBlock",
            type_id="ComplexBlock",
            config={
                "nested": {"key1": 1.0, "key2": [1, 2, 3]},
                "list_param": [0.1, 0.2, 0.3],
                "bool_param": True,
                "string_param": "test",
            },
        )
        original = SystemData(name="ComplexConfigSystem", blocks=[block])

        json_str = original.model_dump_json()
        restored = SystemData.model_validate_json(json_str)

        config = restored.blocks[0].config
        assert config["nested"]["key1"] == 1.0
        assert config["nested"]["key2"] == [1, 2, 3]
        assert config["list_param"] == [0.1, 0.2, 0.3]
        assert config["bool_param"] is True
        assert config["string_param"] == "test"

    def test_ui_data_roundtrip(self) -> None:
        """Test block and system UI data roundtrip."""
        block = BlockData(
            name="UIBlock",
            type_id="Block",
            config={},
            ui_data={"position": {"x": 100, "y": 200}, "color": "blue"},
        )
        original = SystemData(
            name="UISystem",
            blocks=[block],
            ui_data={"canvas_offset": {"x": 0, "y": 0}, "zoom": 1.5},
        )

        json_str = original.model_dump_json()
        restored = SystemData.model_validate_json(json_str)

        assert restored.blocks[0].ui_data["position"]["x"] == 100
        assert restored.blocks[0].ui_data["color"] == "blue"
        assert restored.ui_data["canvas_offset"]["x"] == 0
        assert restored.ui_data["zoom"] == 1.5

    def test_cross_subsystem_connection_roundtrip(self) -> None:
        """Test connections crossing subsystem boundaries roundtrip."""
        inner_system = SystemData(
            name="InnerSystem",
            blocks=[BlockData(name="InnerBlock", type_id="Block", config={})],
        )

        connection = ConnectionData(
            src=PortRef(path="OuterBlock::output"),
            dst=PortRef(path="InnerSystem.InnerBlock::input"),
        )

        original = SystemData(
            name="OuterSystem",
            blocks=[BlockData(name="OuterBlock", type_id="Block", config={})],
            subsystems=[inner_system],
            connections=[connection],
        )

        json_str = original.model_dump_json()
        restored = SystemData.model_validate_json(json_str)

        assert len(restored.connections) == 1
        assert restored.connections[0].src.path == "OuterBlock::output"
        assert restored.connections[0].dst.path == "InnerSystem.InnerBlock::input"

    def test_special_characters_in_names_roundtrip(self) -> None:
        """Test names with special characters roundtrip."""
        block = BlockData(
            name="Block_With_Underscores",
            type_id="my.module.Block123",
            config={"param-name": "value_123"},
        )
        original = SystemData(name="System_123", blocks=[block])

        json_str = original.model_dump_json()
        restored = SystemData.model_validate_json(json_str)

        assert restored.name == "System_123"
        assert restored.blocks[0].name == "Block_With_Underscores"
        assert restored.blocks[0].type_id == "my.module.Block123"

    def test_empty_subsystems_array_roundtrip(self) -> None:
        """Test that empty arrays are preserved."""
        original = SystemData(
            name="EmptyArrays",
            subsystems=[],
            blocks=[],
            connections=[],
            exposed_inputs=[],
            exposed_outputs=[],
        )

        json_str = original.model_dump_json()
        restored = SystemData.model_validate_json(json_str)

        assert restored.subsystems == []
        assert restored.blocks == []
        assert restored.connections == []
        assert restored.exposed_inputs == []
        assert restored.exposed_outputs == []

    def test_direct_feedthrough_flag_roundtrip(self) -> None:
        """Test is_direct_feedthrough flag roundtrip."""
        feedthrough_block = BlockData(
            name="Feedthrough",
            type_id="Gain",
            config={},
            is_direct_feedthrough=True,
        )
        nonfeedthrough_block = BlockData(
            name="NonFeedthrough",
            type_id="Integrator",
            config={},
            is_direct_feedthrough=False,
        )

        original = SystemData(
            name="FeedthroughTest",
            blocks=[feedthrough_block, nonfeedthrough_block],
        )

        json_str = original.model_dump_json()
        restored = SystemData.model_validate_json(json_str)

        assert restored.blocks[0].is_direct_feedthrough is True
        assert restored.blocks[1].is_direct_feedthrough is False
