"""Tests for discrete blocks: Memory, Delay."""

import numpy as np
import pytest
from fly_ruler_core.core.types import SymbolGroup

from fly_ruler_std.backends import NumpyBackend

from .conftest import _add_block, _empty, _sg  # noqa: F401

# ============================================================================
# Memory — definition + compute
# ============================================================================


class TestMemoryDefinition:
    def test_definition(self):
        from fly_ruler_std.blocks.discrete.memory import Memory, _MemoryConfig

        config = _MemoryConfig(shape=(2,))
        definition = Memory.define(config)
        assert "input" in definition.inputs
        assert "output" in definition.outputs
        assert "mem" in definition.discrete_states
        assert definition.inputs["input"].dim == (2,)
        assert definition.outputs["output"].dim == (2,)


class TestMemoryCompute:
    def test_stores_input(self, system):
        from fly_ruler_std.blocks.discrete.memory import Memory, _MemoryConfig

        mem = _add_block(system, Memory, "mem", _MemoryConfig(shape=(2,)))
        u = SymbolGroup({"input": np.array([3.0, 4.0])})
        xd = _sg(mem=np.array([0.0, 0.0]))
        next_xd = mem.compute_next_step(np.array(0.0), _empty, xd, u, _empty)
        assert NumpyBackend.asarray(next_xd.mem).tolist() == [3.0, 4.0]

    def test_output_is_previous_state(self, system):
        from fly_ruler_std.blocks.discrete.memory import Memory, _MemoryConfig

        mem = _add_block(system, Memory, "mem", _MemoryConfig(shape=(1,)))
        xd = _sg(mem=np.array([42.0]))
        out = mem.compute_state_dep_outputs(np.array(0.0), _empty, xd, _empty)
        assert NumpyBackend.asarray(out.output).item() == 42.0

    def test_scalar_shape(self, system):
        from fly_ruler_std.blocks.discrete.memory import Memory, _MemoryConfig

        mem = _add_block(system, Memory, "mem", _MemoryConfig(shape=(1,)))
        u = SymbolGroup({"input": np.array([-5.0])})
        xd = _sg(mem=np.array([10.0]))
        next_xd = mem.compute_next_step(np.array(0.0), _empty, xd, u, _empty)
        assert NumpyBackend.asarray(next_xd.mem).item() == -5.0


# ============================================================================
# Delay — definition + compute + edge cases
# ============================================================================


class TestDelayDefinition:
    def test_definition(self):
        from fly_ruler_std.blocks.discrete.delay import Delay, _DelayConfig

        config = _DelayConfig(shape=(3,), steps=2)
        definition = Delay.define(config)
        assert "u" in definition.inputs
        assert "y" in definition.outputs
        assert "buffer" in definition.discrete_states
        assert definition.inputs["u"].dim == (3,)

    def test_multi_step_buffer_shape(self):
        from fly_ruler_std.blocks.discrete.delay import Delay, _DelayConfig

        config = _DelayConfig(shape=(2, 3), steps=5)
        definition = Delay.define(config)
        assert definition.discrete_states["buffer"].dim == (5, 6)

    def test_matrix_input(self):
        from fly_ruler_std.blocks.discrete.delay import Delay, _DelayConfig

        config = _DelayConfig(shape=(2, 3), steps=1)
        definition = Delay.define(config)
        assert definition.inputs["u"].dim == (2, 3)


class TestDelayCompute:
    def test_one_step_initial(self, system):
        from fly_ruler_std.blocks.discrete.delay import Delay, _DelayConfig

        delay = _add_block(system, Delay, "delay", _DelayConfig(shape=(1,), steps=1))
        xd = _sg(buffer=np.zeros((1, 1)))
        out = delay.compute_state_dep_outputs(np.array(0.0), _empty, xd, _empty)
        assert NumpyBackend.asarray(out.y).item() == 0.0

    def test_one_step_after_update(self, system):
        from fly_ruler_std.blocks.discrete.delay import Delay, _DelayConfig

        delay = _add_block(system, Delay, "delay", _DelayConfig(shape=(1,), steps=1))
        u = _sg(u=np.array([5.0]))
        xd = _sg(buffer=np.zeros((1, 1)))
        next_xd = delay.compute_next_step(np.array(0.0), _empty, xd, u, _empty)
        out = delay.compute_state_dep_outputs(np.array(0.0), _empty, next_xd, _empty)
        assert NumpyBackend.asarray(out.y).item() == 5.0

    def test_two_steps(self, system):
        from fly_ruler_std.blocks.discrete.delay import Delay, _DelayConfig

        delay = _add_block(system, Delay, "delay", _DelayConfig(shape=(1,), steps=2))
        xd = _sg(buffer=np.zeros((2, 1)))
        u1 = _sg(u=np.array([10.0]))
        u2 = _sg(u=np.array([20.0]))

        xd = delay.compute_next_step(np.array(0.0), _empty, xd, u1, _empty)
        out1 = delay.compute_state_dep_outputs(np.array(0.0), _empty, xd, _empty)
        assert NumpyBackend.asarray(out1.y).item() == 0.0

        xd = delay.compute_next_step(np.array(0.0), _empty, xd, u2, _empty)
        out2 = delay.compute_state_dep_outputs(np.array(0.0), _empty, xd, _empty)
        assert NumpyBackend.asarray(out2.y).item() == 10.0

    def test_vector_input(self, system):
        from fly_ruler_std.blocks.discrete.delay import Delay, _DelayConfig

        delay = _add_block(system, Delay, "delay", _DelayConfig(shape=(3,), steps=1))
        xd = _sg(buffer=np.zeros((1, 3)))
        u = _sg(u=np.array([1.0, 2.0, 3.0]))
        xd = delay.compute_next_step(np.array(0.0), _empty, xd, u, _empty)
        out = delay.compute_state_dep_outputs(np.array(0.0), _empty, xd, _empty)
        np.testing.assert_array_equal(
            NumpyBackend.asarray(out.y), np.array([1.0, 2.0, 3.0])
        )


class TestDelayConfigValidation:
    def test_zero_steps(self):
        from pydantic import ValidationError

        from fly_ruler_std.blocks.discrete.delay import _DelayConfig

        with pytest.raises(ValidationError):
            _DelayConfig(shape=(1,), steps=0)
