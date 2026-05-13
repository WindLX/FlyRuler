"""Tests for connection blocks: Mux, Demux, Selector."""

import numpy as np
import pytest
from fly_ruler_core.core.types import SymbolGroup

from fly_ruler_std.backends import NumpyBackend

from .conftest import _add_block, _empty, _sg  # noqa: F401

# ============================================================================
# Mux — definition
# ============================================================================


class TestMuxDefinition:
    def test_definition(self):
        from fly_ruler_std.blocks.connection.mux import Mux, _MuxConfig

        config = _MuxConfig(input_sizes=[2, 3, 1])
        definition = Mux.define(config)
        assert "in0" in definition.inputs
        assert "in1" in definition.inputs
        assert "in2" in definition.inputs
        assert "out" in definition.outputs
        assert definition.outputs["out"].dim == (6,)

    def test_single_input_definition(self):
        from fly_ruler_std.blocks.connection.mux import Mux, _MuxConfig

        config = _MuxConfig(input_sizes=[1])
        definition = Mux.define(config)
        assert "in0" in definition.inputs
        assert len(definition.inputs) == 1
        assert definition.outputs["out"].dim == (1,)


class TestMuxCompute:
    def test_two_scalars(self, system):
        from fly_ruler_std.blocks.connection.mux import Mux, _MuxConfig

        mux = _add_block(system, Mux, "mux", _MuxConfig(input_sizes=[1, 1]))
        u = _sg(in0=np.array([3.0]), in1=np.array([7.0]))
        out = mux.compute_input_dep_outputs(np.array(0.0), _empty, _empty, u, _empty)
        np.testing.assert_array_equal(
            NumpyBackend.asarray(out.out), np.array([3.0, 7.0])
        )

    def test_three_vectors(self, system):
        from fly_ruler_std.blocks.connection.mux import Mux, _MuxConfig

        mux = _add_block(system, Mux, "mux", _MuxConfig(input_sizes=[2, 3, 1]))
        u = _sg(
            in0=np.array([1.0, 2.0]), in1=np.array([3.0, 4.0, 5.0]), in2=np.array([6.0])
        )
        out = mux.compute_input_dep_outputs(np.array(0.0), _empty, _empty, u, _empty)
        np.testing.assert_array_equal(
            NumpyBackend.asarray(out.out), np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0])
        )

    def test_single_input(self, system):
        from fly_ruler_std.blocks.connection.mux import Mux, _MuxConfig

        mux = _add_block(system, Mux, "mux", _MuxConfig(input_sizes=[5]))
        u = _sg(in0=np.array([1.0, 2.0, 3.0, 4.0, 5.0]))
        out = mux.compute_input_dep_outputs(np.array(0.0), _empty, _empty, u, _empty)
        np.testing.assert_array_equal(
            NumpyBackend.asarray(out.out), np.array([1.0, 2.0, 3.0, 4.0, 5.0])
        )


# ============================================================================
# Demux — definition + compute
# ============================================================================


class TestDemuxDefinition:
    def test_definition(self):
        from fly_ruler_std.blocks.connection.demux import Demux, _DemuxConfig

        config = _DemuxConfig(output_sizes=[2, 3])
        definition = Demux.define(config)
        assert "in" in definition.inputs
        assert "out0" in definition.outputs
        assert "out1" in definition.outputs
        assert definition.inputs["in"].dim == (5,)


class TestDemuxCompute:
    def test_two_outputs(self, system):
        from fly_ruler_std.blocks.connection.demux import Demux, _DemuxConfig

        demux = _add_block(system, Demux, "demux", _DemuxConfig(output_sizes=[2, 3]))
        u = SymbolGroup({"in": np.array([1.0, 2.0, 3.0, 4.0, 5.0])})
        out = demux.compute_input_dep_outputs(np.array(0.0), _empty, _empty, u, _empty)
        assert NumpyBackend.asarray(out.out0).tolist() == [1.0, 2.0]
        assert NumpyBackend.asarray(out.out1).tolist() == [3.0, 4.0, 5.0]

    def test_three_outputs(self, system):
        from fly_ruler_std.blocks.connection.demux import Demux, _DemuxConfig

        demux = _add_block(system, Demux, "demux", _DemuxConfig(output_sizes=[1, 2, 3]))
        u = SymbolGroup({"in": np.array([10.0, 20.0, 30.0, 40.0, 50.0, 60.0])})
        out = demux.compute_input_dep_outputs(np.array(0.0), _empty, _empty, u, _empty)
        assert NumpyBackend.asarray(out.out0).tolist() == [10.0]
        assert NumpyBackend.asarray(out.out1).tolist() == [20.0, 30.0]
        assert NumpyBackend.asarray(out.out2).tolist() == [40.0, 50.0, 60.0]

    def test_single_output(self, system):
        from fly_ruler_std.blocks.connection.demux import Demux, _DemuxConfig

        demux = _add_block(system, Demux, "demux", _DemuxConfig(output_sizes=[3]))
        u = SymbolGroup({"in": np.array([7.0, 8.0, 9.0])})
        out = demux.compute_input_dep_outputs(np.array(0.0), _empty, _empty, u, _empty)
        assert NumpyBackend.asarray(out.out0).tolist() == [7.0, 8.0, 9.0]


# ============================================================================
# Selector — definition + compute + config
# ============================================================================


class TestSelectorDefinition:
    def test_definition(self):
        from fly_ruler_std.blocks.connection.selector import Selector, _SelectorConfig

        config = _SelectorConfig(input_size=5, output_size=2, select_indices=[1, 3])
        definition = Selector.define(config)
        assert "in" in definition.inputs
        assert "out" in definition.outputs
        assert definition.inputs["in"].dim == (5,)
        assert definition.outputs["out"].dim == (2,)


class TestSelectorCompute:
    def test_basic(self, system):
        from fly_ruler_std.blocks.connection.selector import Selector, _SelectorConfig

        sel = _add_block(
            system,
            Selector,
            "sel",
            _SelectorConfig(input_size=5, output_size=2, select_indices=[1, 3]),
        )
        u = SymbolGroup({"in": np.array([10.0, 20.0, 30.0, 40.0, 50.0])})
        out = sel.compute_input_dep_outputs(np.array(0.0), _empty, _empty, u, _empty)
        np.testing.assert_array_equal(
            NumpyBackend.asarray(out.out), np.array([20.0, 40.0])
        )

    def test_first_last(self, system):
        from fly_ruler_std.blocks.connection.selector import Selector, _SelectorConfig

        sel = _add_block(
            system,
            Selector,
            "sel",
            _SelectorConfig(input_size=4, output_size=2, select_indices=[0, 3]),
        )
        u = SymbolGroup({"in": np.array([1.0, 2.0, 3.0, 4.0])})
        out = sel.compute_input_dep_outputs(np.array(0.0), _empty, _empty, u, _empty)
        np.testing.assert_array_equal(
            NumpyBackend.asarray(out.out), np.array([1.0, 4.0])
        )

    def test_single_element(self, system):
        from fly_ruler_std.blocks.connection.selector import Selector, _SelectorConfig

        sel = _add_block(
            system,
            Selector,
            "sel",
            _SelectorConfig(input_size=3, output_size=1, select_indices=[2]),
        )
        u = SymbolGroup({"in": np.array([100.0, 200.0, 300.0])})
        out = sel.compute_input_dep_outputs(np.array(0.0), _empty, _empty, u, _empty)
        np.testing.assert_array_equal(NumpyBackend.asarray(out.out), np.array([300.0]))


class TestSelectorConfigValidation:
    def test_invalid_output_size(self):
        from pydantic import ValidationError

        from fly_ruler_std.blocks.connection.selector import _SelectorConfig

        with pytest.raises(ValidationError):
            _SelectorConfig(input_size=3, output_size=0, select_indices=[0, 1, 2])
