"""
Unit tests for fly_ruler_core.system module.

使用真实的 PyTopology、Backend、Block 进行测试。
"""

from typing import Any

import pytest
from fly_ruler_core.core.backend import MathBackend
from fly_ruler_core.core.block import Block, ConfiglessBlock
from fly_ruler_core.core.interface import BlockConfig, BlockDefinition
from fly_ruler_core.core.system import System


def _make_system(backend_cls: type[MathBackend[Any]]) -> System[Any]:
    """Create a root System for testing."""
    return System(backend=backend_cls, name="RootSystem")


class SimpleBlock(ConfiglessBlock[Any]):
    """A block with no ports."""

    pass


class IOBlock(ConfiglessBlock[Any]):
    """A block with one input and one output."""

    @classmethod
    def define(cls, config: BlockConfig) -> BlockDefinition:
        d = BlockDefinition()
        d.declare_input("in", (1,))
        d.declare_output("out", (1,))
        return d


class TestSystem:
    """Tests for the System class."""

    @pytest.fixture
    def root_system(self, backend_cls: type[MathBackend[Any]]) -> System[Any]:
        """Create a real root System."""
        return _make_system(backend_cls)

    def test_root_system_creation(
        self, root_system: System[Any], backend_cls: type[MathBackend[Any]]
    ) -> None:
        """Test creating a root system."""
        assert root_system.name == "RootSystem"
        assert root_system.backend == backend_cls

    def test_root_system_has_topology(self, root_system: System[Any]) -> None:
        """Test that root system has topology."""
        assert root_system.topology is not None

    def test_root_system_empty_subsystems(self, root_system: System[Any]) -> None:
        """Test that root system starts with empty subsystems."""
        assert root_system.subsystems == {}

    def test_root_system_empty_blocks(self, root_system: System[Any]) -> None:
        """Test that root system starts with empty blocks."""
        assert root_system.blocks == {}

    def test_root_system_empty_connections(self, root_system: System[Any]) -> None:
        """Test that root system starts with empty connections."""
        assert root_system.connections == []

    def test_root_system_empty_exposed_ports(self, root_system: System[Any]) -> None:
        """Test that root system starts with empty exposed ports."""
        assert root_system.input_ports == {}
        assert root_system.output_ports == {}

    def test_add_subsystem(self, root_system: System[Any]) -> None:
        """Test adding a subsystem."""
        child = root_system.add_subsystem("ChildSystem")

        assert child.name == "ChildSystem"
        assert "ChildSystem" in root_system.subsystems
        assert root_system.subsystems["ChildSystem"] is child

    def test_add_multiple_subsystems(self, root_system: System[Any]) -> None:
        """Test adding multiple subsystems."""
        _child1 = root_system.add_subsystem("Subsystem1")
        _child2 = root_system.add_subsystem("Subsystem2")

        assert len(root_system.subsystems) == 2
        assert "Subsystem1" in root_system.subsystems
        assert "Subsystem2" in root_system.subsystems

    def test_subsystem_parent_reference(self, root_system: System[Any]) -> None:
        """Test that subsystem references parent topology."""
        child = root_system.add_subsystem("ChildSystem")
        assert child.topology is root_system.topology

    def test_nested_subsystems(self, root_system: System[Any]) -> None:
        """Test creating nested subsystems."""
        level1 = root_system.add_subsystem("Level1")
        level2 = level1.add_subsystem("Level2")

        assert "Level1" in root_system.subsystems
        assert "Level2" in level1.subsystems
        assert level2 in root_system.subsystems["Level1"].subsystems.values()

    def test_add_block(self, root_system: System[Any]) -> None:
        """Test adding a block to the system."""
        block = root_system.add_block(SimpleBlock, "TestBlock")

        assert isinstance(block, Block)
        assert block.name == "TestBlock"
        assert "TestBlock" in root_system.blocks
        assert root_system.blocks["TestBlock"] is block

    def test_add_block_with_config(self, root_system: System[Any]) -> None:
        """Test adding a block with configuration."""

        class GainConfig(BlockConfig):
            gain: float = 1.0

        class GainBlock(Block[GainConfig, Any]):
            Config = GainConfig

        block = root_system.add_block(
            GainBlock, "GainBlock", config=GainConfig(gain=2.5)
        )

        assert isinstance(block, Block)
        assert block.config.gain == 2.5

    def test_add_multiple_blocks(self, root_system: System[Any]) -> None:
        """Test adding multiple blocks."""
        root_system.add_block(SimpleBlock, "Block1")
        root_system.add_block(SimpleBlock, "Block2")
        root_system.add_block(SimpleBlock, "Block3")

        assert len(root_system.blocks) == 3
        assert "Block1" in root_system.blocks
        assert "Block2" in root_system.blocks
        assert "Block3" in root_system.blocks

    def test_connect_ports(self, root_system: System[Any]) -> None:
        """Test connecting two ports."""
        src = root_system.add_block(IOBlock, "Src")
        dst = root_system.add_block(IOBlock, "Dst")

        root_system.connect(src.outputs["out"], dst.inputs["in"])

        assert len(root_system.connections) == 1
        assert root_system.connections[0][0] is src.outputs["out"]
        assert root_system.connections[0][1] is dst.inputs["in"]

    def test_connect_multiple_ports(self, root_system: System[Any]) -> None:
        """Test connecting multiple port pairs."""
        blocks = []
        for i in range(3):
            blk = root_system.add_block(IOBlock, f"Block{i}")
            blocks.append(blk)

        # Connect Block0 -> Block1 -> Block2
        root_system.connect(blocks[0].outputs["out"], blocks[1].inputs["in"])
        root_system.connect(blocks[1].outputs["out"], blocks[2].inputs["in"])

        assert len(root_system.connections) == 2

    def test_wire_multiple_connections(self, root_system: System[Any]) -> None:
        """Test connecting multiple declared port pairs."""
        src = root_system.add_block(IOBlock, "Src")
        mid = root_system.add_block(IOBlock, "Mid")
        dst = root_system.add_block(IOBlock, "Dst")

        root_system.wire(
            src.outputs["out"] >> mid.inputs["in"],
            mid.outputs["out"] >> dst.inputs["in"],
        )

        assert root_system.connections == [
            (src.outputs["out"], mid.inputs["in"]),
            (mid.outputs["out"], dst.inputs["in"]),
        ]

    def test_add_input(self, root_system: System[Any]) -> None:
        """Test adding a system input port."""
        block = root_system.add_block(IOBlock, "Block")

        inp = root_system.add_input("external_input", dim=block.inputs["in"].dim)
        root_system.connect(inp, block.inputs["in"])

        assert "external_input" in root_system.input_ports
        assert root_system.input_ports["external_input"] is not None

    def test_add_output(self, root_system: System[Any]) -> None:
        """Test adding a system output port."""
        block = root_system.add_block(IOBlock, "Block")

        out = root_system.add_output("external_output", dim=block.outputs["out"].dim)
        root_system.connect(block.outputs["out"], out)

        assert "external_output" in root_system.output_ports
        assert root_system.output_ports["external_output"] is not None

    def test_added_subsystem_is_bound_as_attribute(
        self, root_system: System[Any]
    ) -> None:
        """Test accessing subsystem via a bound attribute."""
        child = root_system.add_subsystem("Child")

        assert hasattr(root_system, "Child")
        accessed = root_system.__dict__["Child"]

        assert accessed is child

    def test_added_block_is_bound_as_attribute(self, root_system: System[Any]) -> None:
        """Test accessing block via a bound attribute."""
        block = root_system.add_block(SimpleBlock, "TestBlock")

        assert hasattr(root_system, "TestBlock")
        accessed = root_system.__dict__["TestBlock"]

        assert accessed is block

    def test_input_port_is_bound_as_attribute(self, root_system: System[Any]) -> None:
        """Test accessing system input via a bound attribute."""
        block = root_system.add_block(IOBlock, "Block")
        inp = root_system.add_input("input_port", dim=block.inputs["in"].dim)
        root_system.connect(inp, block.inputs["in"])

        assert hasattr(root_system, "input_port")
        accessed = root_system.__dict__["input_port"]

        assert accessed is root_system.input_ports["input_port"]

    def test_output_port_is_bound_as_attribute(self, root_system: System[Any]) -> None:
        """Test accessing system output via a bound attribute."""
        block = root_system.add_block(IOBlock, "Block")
        out = root_system.add_output("output_port", dim=block.outputs["out"].dim)
        root_system.connect(block.outputs["out"], out)

        assert hasattr(root_system, "output_port")
        accessed = root_system.__dict__["output_port"]

        assert accessed is root_system.output_ports["output_port"]

    def test_nonexistent_attribute_raises_error(self, root_system: System[Any]) -> None:
        """Test that accessing nonexistent attribute raises AttributeError."""
        with pytest.raises(AttributeError) as exc_info:
            object.__getattribute__(root_system, "Nonexistent")

        assert "Nonexistent" in str(exc_info.value)

    def test_system_str_representation(self, root_system: System[Any]) -> None:
        """Test string representation of system."""
        str_repr = str(root_system)

        assert "System" in str_repr
        assert root_system.path in str_repr

    def test_system_repr_representation(self, root_system: System[Any]) -> None:
        """Test repr representation of system."""
        repr_str = repr(root_system)

        assert "System" in repr_str

    def test_add_anonymous_block_auto_naming(self, root_system: System[Any]) -> None:
        """Test anonymous blocks get unique auto-generated names."""
        cmd = root_system.add_input("cmd", dim=(1,))

        anon1_outputs, anon1 = root_system.add_anonymous_block(
            inputs={"sig": cmd},
            outputs={"out": {"dim": (1,), "dtype": "Float"}},
            compute=lambda t, u, _: {"out": u.sig},
        )
        anon2_outputs, anon2 = root_system.add_anonymous_block(
            inputs={"sig": cmd},
            outputs={"out": {"dim": (1,), "dtype": "Float"}},
            compute=lambda t, u, _: {"out": u.sig},
        )

        assert anon1.name.startswith("_anon_")
        assert anon2.name.startswith("_anon_")
        assert anon1.name != anon2.name
        assert anon1.name in root_system.blocks
        assert anon2.name in root_system.blocks

    def test_add_anonymous_block_custom_name(self, root_system: System[Any]) -> None:
        """Test anonymous block with a custom name."""
        cmd = root_system.add_input("cmd", dim=(1,))

        anon_outputs, anon = root_system.add_anonymous_block(
            inputs={"sig": cmd},
            outputs={"out": {"dim": (1,), "dtype": "Float"}},
            compute=lambda t, u, _: {"out": u.sig},
            name="my_slice",
        )

        assert anon.name == "my_slice"
        assert "my_slice" in root_system.blocks
        assert hasattr(root_system, "my_slice")

    def test_add_anonymous_block_duplicate_name_fails(
        self, root_system: System[Any]
    ) -> None:
        """Test that duplicate anonymous block names raise an error."""
        cmd = root_system.add_input("cmd", dim=(1,))
        root_system.add_anonymous_block(
            inputs={"sig": cmd},
            outputs={"out": {"dim": (1,), "dtype": "Float"}},
            compute=lambda t, u, _: {"out": u.sig},
            name="dup",
        )

        with pytest.raises(ValueError, match="already exists"):
            root_system.add_anonymous_block(
                inputs={"sig": cmd},
                outputs={"out": {"dim": (1,), "dtype": "Float"}},
                compute=lambda t, u, _: {"out": u.sig},
                name="dup",
            )

    def test_add_anonymous_block_port_inference(self, root_system: System[Any]) -> None:
        """Test that input dimensions are inferred from Port objects."""
        src = root_system.add_block(IOBlock, "Src")

        anon_outputs, anon = root_system.add_anonymous_block(
            inputs={"sig": src.outputs["out"]},
            outputs={"out": {"dim": (1,), "dtype": "Float"}},
            compute=lambda t, u, _: {"out": u.sig},
        )

        assert anon.inputs["sig"].dim == (1,)
        assert anon.inputs["sig"].dtype == "Float"

    def test_add_anonymous_block_wiring(self, root_system: System[Any]) -> None:
        """Test wiring anonymous blocks into the topology."""
        src = root_system.add_block(IOBlock, "Src")
        dst = root_system.add_block(IOBlock, "Dst")

        anon_outputs, anon = root_system.add_anonymous_block(
            inputs={"sig": src.outputs["out"]},
            outputs={"out": {"dim": (1,), "dtype": "Float"}},
            compute=lambda t, u, _: {"out": u.sig},
        )

        # anon.inputs["sig"] is already wired by add_anonymous_block
        root_system.wire(
            anon.outputs["out"] >> dst.inputs["in"],
        )

        assert len(root_system.connections) == 2

    def test_add_anonymous_block_multiple_outputs(
        self, root_system: System[Any]
    ) -> None:
        """Test anonymous block with multiple outputs."""
        cmd = root_system.add_input("cmd", dim=(3,))

        anon_outputs, anon = root_system.add_anonymous_block(
            inputs={"sig": cmd},
            outputs={
                "out0": {"dim": (1,), "dtype": "Float"},
                "out1": {"dim": (2,), "dtype": "Float"},
            },
            compute=lambda t, u, _: {"out0": u.sig[0:1], "out1": u.sig[1:3]},
        )

        assert "out0" in anon.outputs
        assert "out1" in anon.outputs
        assert anon.outputs["out0"].dim == (1,)
        assert anon.outputs["out1"].dim == (2,)
