"""
Integration tests for serialization.
"""

from pathlib import Path
from tempfile import mkdtemp
from typing import Any

import pytest
from fly_ruler_core.core.backend import MathBackend
from fly_ruler_core.core.block import Block, ConfiglessBlock
from fly_ruler_core.core.interface import BlockConfig, BlockDefinition
from fly_ruler_core.core.system import System
from fly_ruler_core.serializers import (
    BlockSchema,
    ConnectionSchema,
    SystemSchema,
    dump_system,
    dump_system_to_file,
)


class IOBlock(ConfiglessBlock[Any]):
    """A block with one input and one output."""

    @classmethod
    def define(cls, config: BlockConfig) -> BlockDefinition:
        d = BlockDefinition()
        d.declare_input("in", (1,))
        d.declare_output("out", (1,))
        return d


class MultiPortBlock(ConfiglessBlock[Any]):
    """A block with multiple I/O and a state."""

    @classmethod
    def define(cls, config: BlockConfig) -> BlockDefinition:
        d = BlockDefinition()
        d.declare_input("setpoint", (1,))
        d.declare_input("feedback", (1,))
        d.declare_output("control", (1,))
        d.declare_state("integrator", (1,), manifold="Euclidean")
        d.declare_param("gain", (1,), default=1.0)
        return d


class TestSystemSchema:
    """Tests for SystemSchema serialization."""

    def test_empty_system_roundtrip(self) -> None:
        original = SystemSchema(name="EmptySystem")

        json_str = original.model_dump_json()
        restored = SystemSchema.model_validate_json(json_str)

        assert restored.name == original.name
        assert restored.subsystems == []
        assert restored.blocks == []
        assert restored.connections == []
        assert restored.exposed_inputs == []
        assert restored.exposed_outputs == []

    def test_block_schema(self) -> None:
        block = BlockSchema(
            name="Gain",
            type_id="Gain",
            config={"gain": 2.5},
            definition={
                "inputs": {},
                "outputs": {
                    "out": {
                        "name": "out",
                        "dim": [1],
                        "dtype": "Float",
                        "description": "Output",
                        "unit": "V",
                    }
                },
                "states": {},
                "discrete_states": {},
                "params": {},
            },
        )
        system = SystemSchema(name="Test", blocks=[block])

        json_str = system.model_dump_json()
        restored = SystemSchema.model_validate_json(json_str)

        assert len(restored.blocks) == 1
        assert restored.blocks[0].name == "Gain"
        assert restored.blocks[0].type_id == "Gain"
        assert restored.blocks[0].config == {"gain": 2.5}
        assert restored.blocks[0].definition["outputs"]["out"]["unit"] == "V"

    def test_connections_roundtrip(self) -> None:
        conns = [
            ConnectionSchema(src="Source::output", dst="Gain::input"),
            ConnectionSchema(src="Gain::output", dst="Sink::input"),
        ]
        system = SystemSchema(name="Chained", connections=conns)

        json_str = system.model_dump_json()
        restored = SystemSchema.model_validate_json(json_str)

        assert len(restored.connections) == 2
        assert restored.connections[0].src == "Source::output"
        assert restored.connections[0].dst == "Gain::input"
        assert restored.connections[1].src == "Gain::output"
        assert restored.connections[1].dst == "Sink::input"

    def test_nested_subsystems_roundtrip(self) -> None:
        level3 = SystemSchema(name="Level3")
        level2 = SystemSchema(name="Level2", subsystems=[level3])
        level1 = SystemSchema(name="Level1", subsystems=[level2])
        root = SystemSchema(name="Root", subsystems=[level1])

        json_str = root.model_dump_json()
        restored = SystemSchema.model_validate_json(json_str)

        assert restored.name == "Root"
        assert len(restored.subsystems) == 1
        assert restored.subsystems[0].name == "Level1"
        assert restored.subsystems[0].subsystems[0].name == "Level2"
        assert restored.subsystems[0].subsystems[0].subsystems[0].name == "Level3"

    def test_exposed_ports_roundtrip(self) -> None:
        system = SystemSchema(
            name="Exposed",
            exposed_inputs=[
                {
                    "name": "sys_in",
                    "dim": [1],
                    "dtype": "Float",
                    "description": "",
                    "unit": "",
                    "target_port_path": "Block::input",
                }
            ],
            exposed_outputs=[
                {
                    "name": "sys_out",
                    "dim": [1],
                    "dtype": "Float",
                    "description": "",
                    "unit": "",
                    "target_port_path": "Block::output",
                }
            ],
        )

        json_str = system.model_dump_json()
        restored = SystemSchema.model_validate_json(json_str)

        assert len(restored.exposed_inputs) == 1
        assert restored.exposed_inputs[0]["name"] == "sys_in"
        assert restored.exposed_inputs[0]["target_port_path"] == "Block::input"
        assert len(restored.exposed_outputs) == 1
        assert restored.exposed_outputs[0]["name"] == "sys_out"
        assert restored.exposed_outputs[0]["target_port_path"] == "Block::output"

    def test_cross_subsystem_connection(self) -> None:
        conn = ConnectionSchema(
            src="OuterBlock::output",
            dst="InnerSystem.InnerBlock::input",
        )
        system = SystemSchema(
            name="Outer",
            blocks=[
                BlockSchema(name="OuterBlock", type_id="B", config={}, definition={})
            ],
            subsystems=[SystemSchema(name="InnerSystem")],
            connections=[conn],
        )

        json_str = system.model_dump_json()
        restored = SystemSchema.model_validate_json(json_str)

        assert len(restored.connections) == 1
        assert restored.connections[0].src == "OuterBlock::output"
        assert restored.connections[0].dst == "InnerSystem.InnerBlock::input"


class TestDumpSystem:
    """Tests for dump_system() with real System objects."""

    @pytest.fixture
    def root_system(self, backend_cls: type[MathBackend[Any]]) -> System[Any]:
        return System(backend=backend_cls, name="Root")

    def test_dump_empty_system(self, root_system: System[Any]) -> None:
        result = dump_system(root_system)

        assert isinstance(result, SystemSchema)
        assert result.name == "Root"
        assert result.blocks == []
        assert result.subsystems == []
        assert result.connections == []
        assert result.exposed_inputs == []
        assert result.exposed_outputs == []
        assert result.interface_aliases == []

    def test_dump_system_with_blocks(self, root_system: System[Any]) -> None:
        root_system.add_block(IOBlock, "Src")
        root_system.add_block(IOBlock, "Dst")

        result = dump_system(root_system)

        assert len(result.blocks) == 2
        names = {b.name for b in result.blocks}
        assert names == {"Src", "Dst"}

        # Verify BlockDefinition is serialized
        for block in result.blocks:
            assert "inputs" in block.definition
            assert "outputs" in block.definition
            assert "in" in block.definition["inputs"]
            assert "out" in block.definition["outputs"]

    def test_dump_system_with_connections(self, root_system: System[Any]) -> None:
        src = root_system.add_block(IOBlock, "Src")
        dst = root_system.add_block(IOBlock, "Dst")
        root_system.connect(src.outputs["out"], dst.inputs["in"])

        result = dump_system(root_system)

        assert len(result.connections) == 1
        assert result.connections[0].src == "Src::out"
        assert result.connections[0].dst == "Dst::in"

    def test_dump_system_with_exposed_ports(self, root_system: System[Any]) -> None:
        block = root_system.add_block(IOBlock, "Block")
        root_system.expose_input("sys_in", block.inputs["in"])
        root_system.expose_output("sys_out", block.outputs["out"])

        result = dump_system(root_system)

        assert len(result.exposed_inputs) == 1
        assert result.exposed_inputs[0]["name"] == "sys_in"
        assert result.exposed_inputs[0]["target_port_path"] == "Block::in"
        assert len(result.exposed_outputs) == 1
        assert result.exposed_outputs[0]["name"] == "sys_out"
        assert result.exposed_outputs[0]["target_port_path"] == "Block::out"

    def test_dump_system_with_nested_subsystems(self, root_system: System[Any]) -> None:
        sub = root_system.add_subsystem("Sub")
        sub.add_block(IOBlock, "Inner")

        result = dump_system(root_system)

        assert len(result.subsystems) == 1
        assert result.subsystems[0].name == "Sub"
        assert len(result.subsystems[0].blocks) == 1
        assert result.subsystems[0].blocks[0].name == "Inner"

    def test_dump_system_connections_use_relative_paths(
        self, root_system: System[Any]
    ) -> None:
        sub = root_system.add_subsystem("Sub")
        b1 = sub.add_block(IOBlock, "B1")
        b2 = sub.add_block(IOBlock, "B2")
        sub.connect(b1.outputs["out"], b2.inputs["in"])

        # Root-level connections: blocks directly in root
        root_b1 = root_system.add_block(IOBlock, "RootB1")
        root_b2 = root_system.add_block(IOBlock, "RootB2")
        root_system.connect(root_b1.outputs["out"], root_b2.inputs["in"])

        result = dump_system(root_system)

        assert len(result.connections) == 1  # only root-level connections
        assert result.connections[0].src == "RootB1::out"
        assert result.connections[0].dst == "RootB2::in"

        # Sub-level connections: relative within sub
        assert len(result.subsystems[0].connections) == 1
        assert result.subsystems[0].connections[0].src == "B1::out"
        assert result.subsystems[0].connections[0].dst == "B2::in"

    def test_dump_system_preserves_block_config(self, root_system: System[Any]) -> None:
        class GainConfig(BlockConfig):
            gain: float = 1.0

        class GainBlock(Block[GainConfig, Any]):
            Config = GainConfig

            @classmethod
            def define(cls, config: GainConfig) -> BlockDefinition:
                d = BlockDefinition()
                d.declare_input("in", (1,))
                d.declare_output("out", (1,))
                return d

        root_system.add_block(GainBlock, "G", config=GainConfig(gain=5.0))

        result = dump_system(root_system)

        assert len(result.blocks) == 1
        assert result.blocks[0].type_id == "GainBlock"
        assert result.blocks[0].config == {"gain": 5.0}

    def test_dump_system_multi_port_block(self, root_system: System[Any]) -> None:
        root_system.add_block(MultiPortBlock, "PID")

        result = dump_system(root_system)

        block = result.blocks[0]
        defn = block.definition
        assert "setpoint" in defn["inputs"]
        assert "feedback" in defn["inputs"]
        assert "control" in defn["outputs"]
        assert "integrator" in defn["states"]
        assert defn["states"]["integrator"]["manifold"] == "Euclidean"
        assert "gain" in defn["params"]
        assert defn["params"]["gain"]["default"] == 1.0

    def test_dump_system_with_interface_aliases(self, root_system: System[Any]) -> None:
        b1 = root_system.add_block(IOBlock, "SensorIMU")
        b2 = root_system.add_block(IOBlock, "SensorGPS")
        root_system.interface.alias("attitude", b1.outputs["out"])
        root_system.interface.alias("navigation", b1.outputs["out"], b2.outputs["out"])

        result = dump_system(root_system)

        assert len(result.interface_aliases) == 2
        assert result.interface_aliases[0].name == "attitude"
        assert result.interface_aliases[0].port_paths == ["SensorIMU::out"]
        assert result.interface_aliases[1].name == "navigation"
        assert result.interface_aliases[1].port_paths == [
            "SensorIMU::out",
            "SensorGPS::out",
        ]

    def test_dump_subsystem_interface_aliases_use_relative_paths(
        self, root_system: System[Any]
    ) -> None:
        sub = root_system.add_subsystem("Sub")
        b = sub.add_block(IOBlock, "Block")
        sub.interface.alias("output", b.outputs["out"])

        result = dump_system(root_system)

        assert len(result.subsystems[0].interface_aliases) == 1
        assert result.subsystems[0].interface_aliases[0].name == "output"
        assert result.subsystems[0].interface_aliases[0].port_paths == ["Block::out"]


class TestDumpSystemToFile:
    """Tests for dump_system_to_file()."""

    @pytest.fixture
    def root_system(self, backend_cls: type[MathBackend[Any]]) -> System[Any]:
        return System(backend=backend_cls, name="Root")

    def test_dump_to_file(self, root_system: System[Any]) -> None:
        root_system.add_block(IOBlock, "Block")
        tmpdir = Path(mkdtemp())
        filepath = tmpdir / "test_system.json"

        result = dump_system_to_file(root_system, filepath)

        assert result == filepath
        assert filepath.exists()
        content = filepath.read_text()
        assert "Root" in content
        assert "Block" in content
        assert '"name": "in"' in content

    def test_dump_to_file_returns_path(self, root_system: System[Any]) -> None:
        tmpdir = Path(mkdtemp())
        filepath = tmpdir / "output.json"

        path = dump_system_to_file(root_system, filepath)

        assert isinstance(path, Path)
        assert path == filepath

    def test_dump_to_file_overwrites_existing(self, root_system: System[Any]) -> None:
        tmpdir = Path(mkdtemp())
        filepath = tmpdir / "system.json"
        filepath.write_text("old content")

        dump_system_to_file(root_system, filepath)

        content = filepath.read_text()
        assert "Root" in content
        assert "old content" not in content
