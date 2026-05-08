"""
Unit tests for blocks module.
"""

import pytest

from fly_ruler_std.blocks import std  # noqa: F401


class TestBlockRegistry:
    """Tests for BlockRegistry functionality."""

    def test_get_block_class(self):
        """Test retrieving block class by type_id."""
        from fly_ruler_std.blocks.registry import global_registry

        cls = global_registry.get_block_class("ConstantGravity")
        assert cls is not None

    def test_get_block_class_not_found(self):
        """Test that KeyError is raised for unknown block type."""
        from fly_ruler_std.blocks.registry import global_registry

        with pytest.raises(KeyError):
            global_registry.get_block_class("NonExistentBlock")

    def test_get_categories(self):
        """Test retrieving all categories."""
        from fly_ruler_std.blocks.registry import global_registry

        categories = global_registry.get_categories()
        assert isinstance(categories, set)
        assert len(categories) > 0

    def test_get_catalog(self):
        """Test generating block catalog."""
        from fly_ruler_std.blocks.registry import global_registry

        catalog = global_registry.get_catalog()
        assert isinstance(catalog, list)
        assert len(catalog) > 0

        # Check catalog item structure
        for item in catalog:
            assert hasattr(item, "type_id")
            assert hasattr(item, "category")
            assert hasattr(item, "config_schema")

    def test_get_config_schema(self):
        """Test retrieving config schema for a block."""
        from fly_ruler_std.blocks.registry import global_registry

        # Memory block has a config with 'shape' field
        schema = global_registry.get_config_schema("Memory")
        assert isinstance(schema, dict)
        assert "properties" in schema


class TestConstantGravityBlock:
    """Tests for ConstantGravity block."""

    def test_definition(self):
        """Test ConstantGravity block definition."""
        from fly_ruler_std.blocks.physics.gravity import ConstantGravity

        definition = ConstantGravity.define(ConstantGravity.Config())
        assert definition is not None
        assert "g_ned" in definition.outputs
        assert "g0" in definition.params
        assert definition.outputs["g_ned"].dim == (3,)


class TestWGS84GravityBlock:
    """Tests for WGS84Gravity block."""

    def test_definition(self):
        """Test WGS84Gravity block definition."""
        from fly_ruler_std.blocks.physics.gravity import WGS84Gravity

        definition = WGS84Gravity.define(WGS84Gravity.Config())
        assert definition is not None
        assert "lla" in definition.inputs
        assert "g_ned" in definition.outputs
        assert definition.inputs["lla"].dim == (3,)
        assert definition.outputs["g_ned"].dim == (3,)


class TestMemoryBlock:
    """Tests for Memory (delay) block."""

    def test_definition(self):
        """Test Memory block definition."""
        from fly_ruler_std.blocks.discrete.memory import Memory, _MemoryConfig

        config = _MemoryConfig(shape=(2,))
        definition = Memory.define(config)

        assert "in" in definition.inputs
        assert "out" in definition.outputs
        assert "mem" in definition.discrete_states
        assert definition.inputs["in"].dim == (2,)
        assert definition.outputs["out"].dim == (2,)


class TestDelayBlock:
    """Tests for Delay block."""

    def test_definition(self):
        """Test Delay block definition."""
        from fly_ruler_std.blocks.discrete.delay import Delay, _DelayConfig

        config = _DelayConfig(shape=(3,), steps=2)
        definition = Delay.define(config)

        assert "u" in definition.inputs
        assert "y" in definition.outputs
        assert "buffer" in definition.discrete_states
        assert definition.inputs["u"].dim == (3,)


class TestMuxBlock:
    """Tests for Mux block."""

    def test_definition(self):
        """Test Mux block definition."""
        from fly_ruler_std.blocks.connection.mux import Mux, _MuxConfig

        config = _MuxConfig(input_sizes=[2, 3, 1])
        definition = Mux.define(config)

        assert "in0" in definition.inputs
        assert "in1" in definition.inputs
        assert "in2" in definition.inputs
        assert "out" in definition.outputs
        assert definition.outputs["out"].dim == (6,)


class TestDemuxBlock:
    """Tests for Demux block."""

    def test_definition(self):
        """Test Demux block definition."""
        from fly_ruler_std.blocks.connection.demux import Demux, _DemuxConfig

        config = _DemuxConfig(output_sizes=[2, 3])
        definition = Demux.define(config)

        assert "in" in definition.inputs
        assert "out0" in definition.outputs
        assert "out1" in definition.outputs
        assert definition.inputs["in"].dim == (5,)


class TestSelectorBlock:
    """Tests for Selector block."""

    def test_definition(self):
        """Test Selector block definition."""
        from fly_ruler_std.blocks.connection.selector import Selector, _SelectorConfig

        config = _SelectorConfig(input_size=5, output_size=2, select_indices=[1, 3])
        definition = Selector.define(config)

        assert "in" in definition.inputs
        assert "out" in definition.outputs
        assert definition.inputs["in"].dim == (5,)
        assert definition.outputs["out"].dim == (2,)


class TestSimpleActuatorBlock:
    """Tests for SimpleActuator block."""

    def test_definition(self):
        """Test SimpleActuator block definition."""
        from fly_ruler_std.blocks.actuator.simple import (
            SimpleActuator,
            _SimpleActuatorConfig,
        )

        config = _SimpleActuatorConfig(adim=2, is_trim=False)
        definition = SimpleActuator.define(config)

        assert "cmd" in definition.inputs
        assert "pos" in definition.outputs
        assert "pos" in definition.states
        assert definition.inputs["cmd"].dim == (2,)


class TestStateSpaceBlock:
    """Tests for StateSpace block."""

    def test_definition(self):
        """Test StateSpace block definition."""
        from fly_ruler_std.blocks.continous.state_space import (
            StateSpace,
            _StateSpaceConfig,
        )

        config = _StateSpaceConfig(xdim=2, udim=1, ydim=1)
        definition = StateSpace.define(config)

        assert "u" in definition.inputs
        assert "y" in definition.outputs
        assert "x" in definition.states
        assert "A" in definition.params
        assert "B" in definition.params
        assert "C" in definition.params
        assert "D" in definition.params


class TestSteadyWindBlock:
    """Tests for SteadyWind block."""

    def test_definition(self):
        """Test SteadyWind block definition."""
        from fly_ruler_std.blocks.wind.steady import SteadyWind, _SteadyWindConfig

        config = _SteadyWindConfig(enable_wind_shear=False)
        definition = SteadyWind.define(config)

        assert "quat" in definition.inputs
        assert "wind_speed" in definition.inputs
        assert "wind_direction" in definition.inputs
        assert "steady_wind" in definition.outputs
        assert definition.inputs["quat"].dim == (4,)


class TestDrydenTurbulenceBlock:
    """Tests for DrydenTurbulence block."""

    def test_definition(self):
        """Test DrydenTurbulence block definition."""
        from fly_ruler_std.blocks.wind.dryden import DrydenTurbulence

        definition = DrydenTurbulence.define(DrydenTurbulence.Config())

        assert "noise" in definition.inputs
        assert "airspeed" in definition.inputs
        assert "altitude" in definition.inputs
        assert "gust_vel_body" in definition.outputs
        assert definition.inputs["noise"].dim == (4,)


class TestWindShearBlock:
    """Tests for WindShear block."""

    def test_definition(self):
        """Test WindShear block definition."""
        from fly_ruler_std.blocks.wind.steady import WindShear

        definition = WindShear.define(WindShear.Config())

        assert "altitude" in definition.inputs
        assert "shear_factor" in definition.outputs
        assert "runway_altitude" in definition.params


class TestBlockImports:
    """Tests for block module imports."""

    def test_import_registry(self):
        """Test importing registry module."""
        from fly_ruler_std.blocks.registry import global_registry, register

        assert global_registry is not None
        assert callable(register)

    def test_import_all_blocks(self):
        """Test importing all block classes."""
        from fly_ruler_std.blocks.actuator.simple import SimpleActuator
        from fly_ruler_std.blocks.connection.demux import Demux
        from fly_ruler_std.blocks.connection.mux import Mux
        from fly_ruler_std.blocks.connection.selector import Selector
        from fly_ruler_std.blocks.continous.state_space import StateSpace
        from fly_ruler_std.blocks.discrete.delay import Delay
        from fly_ruler_std.blocks.discrete.memory import Memory
        from fly_ruler_std.blocks.physics.gravity import ConstantGravity, WGS84Gravity
        from fly_ruler_std.blocks.wind.dryden import DrydenTurbulence
        from fly_ruler_std.blocks.wind.steady import SteadyWind, WindShear

        # Verify all classes exist
        assert ConstantGravity is not None
        assert WGS84Gravity is not None
        assert Memory is not None
        assert Delay is not None
        assert Mux is not None
        assert Demux is not None
        assert Selector is not None
        assert SimpleActuator is not None
        assert StateSpace is not None
        assert SteadyWind is not None
        assert WindShear is not None
        assert DrydenTurbulence is not None
