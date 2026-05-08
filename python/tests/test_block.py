"""
Unit tests for fly_ruler_core.core.block module.

使用真实的 System、Backend 和 ConfiglessBlock 进行测试。
"""

from typing import Any

import pytest
from fly_ruler_core.core.backend import MathBackend
from fly_ruler_core.core.block import ConfiglessBlock
from fly_ruler_core.core.interface import BlockConfig
from fly_ruler_core.core.system import System


def _make_system(backend_cls: type[MathBackend[Any]]) -> System[Any]:
    """Helper to create a root System for testing."""
    return System(backend=backend_cls, name="RootSystem")


class SimpleBlock(ConfiglessBlock[Any]):
    """A simple block for testing."""

    pass


class TestBlock:
    """Tests for the Block base class."""

    @pytest.fixture
    def parent_system(self, backend_cls: type[MathBackend[Any]]) -> System[Any]:
        """Create a real System as block parent."""
        return _make_system(backend_cls)

    def test_block_creation(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test creating a block via System.add_block."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")

        assert block.name == "TestBlock"
        assert block.backend == backend_cls
        assert "TestBlock" in parent_system.blocks

    def test_block_is_direct_feedthrough_default(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test that is_direct_feedthrough defaults to True."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")

        assert block.is_direct_feedthrough is True

    def test_block_is_direct_feedthrough_false(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test setting is_direct_feedthrough to False."""
        block = SimpleBlock(
            backend=backend_cls,
            name="TestBlock",
            parent=parent_system,
            is_direct_feedthrough=False,
        )

        assert block.is_direct_feedthrough is False

    def test_block_has_topology(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test that block has topology reference (same as parent system)."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")

        assert block.topology is parent_system.topology

    def test_block_has_id(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test that block has an ID."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")

        assert block.id is not None

    def test_block_empty_ports_by_default(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test that block starts with empty port dictionaries."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")

        assert block.inputs == {}
        assert block.outputs == {}
        assert block.states == {}
        assert block.discrete_states == {}
        assert block.params == {}

    def test_block_empty_probes_by_default(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test that block starts with empty probes."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")

        assert block.probes == {}

    def test_block_compute_outputs_returns_empty_by_default(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test that compute_outputs returns empty SymbolGroup by default."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")
        from fly_ruler_core.core.types import SymbolGroup

        empty: SymbolGroup[Any] = SymbolGroup()
        result = block.compute_outputs(t=0.0, x=empty, xd=empty, u=empty, p=empty)

        assert isinstance(result, SymbolGroup)
        assert len(result) == 0

    def test_block_compute_derivatives_returns_empty_by_default(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test that compute_derivatives returns empty SymbolGroup by default."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")
        from fly_ruler_core.core.types import SymbolGroup

        empty: SymbolGroup[Any] = SymbolGroup()
        result = block.compute_derivatives(t=0.0, x=empty, xd=empty, u=empty, p=empty)

        assert isinstance(result, SymbolGroup)
        assert len(result) == 0

    def test_block_compute_next_step_returns_empty_by_default(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test that compute_next_step returns empty SymbolGroup by default."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")
        from fly_ruler_core.core.types import SymbolGroup

        empty: SymbolGroup[Any] = SymbolGroup()
        result = block.compute_next_step(t=0.0, x=empty, xd=empty, u=empty, p=empty)

        assert isinstance(result, SymbolGroup)
        assert len(result) == 0

    def test_block_probe(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test probing a value."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")

        result = block.probe("test_probe", 42)

        assert result == 42
        assert "test_probe" in block.probes
        assert block.probes["test_probe"] == 42

    def test_block_reset_probes(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test resetting probes."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")

        block.probe("probe1", 1.0)
        block.probe("probe2", 2.0)

        block.reset_probes()

        assert block.probes == {}

    def test_block_doc(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test block doc property."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")

        doc = block.doc

        assert "TestBlock" in doc
        assert "Block Definition" in doc

    def test_block_str_representation(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test string representation of block."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")

        str_repr = str(block)

        assert "Block" in str_repr
        assert "TestBlock" in str_repr

    def test_block_repr_representation(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test repr representation of block."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")

        repr_str = repr(block)

        assert "Block" in repr_str

    def test_block_config_default(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test that block uses default config when none provided."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")

        assert block.config is not None
        assert isinstance(block.config, BlockConfig)

    def test_block_has_definition(
        self, backend_cls: type[MathBackend[Any]], parent_system: System[Any]
    ) -> None:
        """Test that block has a definition property."""
        block = parent_system.add_block(SimpleBlock, "TestBlock")

        assert block.definition is not None


class TestConfiglessBlock:
    """Tests for the ConfiglessBlock class."""

    def test_configless_block_creation(
        self, backend_cls: type[MathBackend[Any]]
    ) -> None:
        """Test creating a ConfiglessBlock with a real System parent."""
        sys = _make_system(backend_cls)
        block = sys.add_block(SimpleBlock, "SimpleBlock")

        assert block.name == "SimpleBlock"
        assert isinstance(block, ConfiglessBlock)

    def test_configless_block_no_config_param(
        self, backend_cls: type[MathBackend[Any]]
    ) -> None:
        """Test that ConfiglessBlock doesn't require config parameter."""
        from fly_ruler_core.core.interface import BlockConfig

        sys = _make_system(backend_cls)
        block = SimpleBlock(backend=backend_cls, name="SimpleBlock", parent=sys)

        # Should not raise an error
        assert block.config is not None
        assert block.Config == BlockConfig
