"""Tests for continuous blocks: StateSpace."""

import numpy as np
import pytest

from fly_ruler_std.backends import NumpyBackend

from .conftest import _add_block, _empty, _sg  # noqa: F401

# ============================================================================
# StateSpace — definition
# ============================================================================


class TestStateSpaceDefinition:
    def test_definition(self):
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


# ============================================================================
# StateSpace — compute
# ============================================================================


@pytest.fixture
def ss_system():
    from fly_ruler_core import System

    return System(NumpyBackend, name="ss_test")


class TestStateSpaceCompute:
    def test_derivatives(self, ss_system):
        from fly_ruler_std.blocks.continous.state_space import (
            StateSpace,
            _StateSpaceConfig,
        )

        ss = _add_block(
            ss_system, StateSpace, "ss", _StateSpaceConfig(xdim=2, udim=1, ydim=1)
        )
        x = _sg(x=np.array([1.0, 2.0]))
        u = _sg(u=np.array([0.5]))
        p = _sg(
            A=np.array([[0.0, 1.0], [-2.0, -3.0]]),
            B=np.array([[0.0], [1.0]]),
            C=np.array([[1.0, 0.0]]),
            D=np.array([[0.0]]),
        )
        dx = ss.compute_derivatives(np.array(0.0), x, _empty, u, p)
        np.testing.assert_array_almost_equal(
            NumpyBackend.asarray(dx.x), np.array([2.0, -7.5])
        )

    def test_outputs(self, ss_system):
        from fly_ruler_std.blocks.continous.state_space import (
            StateSpace,
            _StateSpaceConfig,
        )

        ss = _add_block(
            ss_system, StateSpace, "ss", _StateSpaceConfig(xdim=2, udim=1, ydim=1)
        )
        x = _sg(x=np.array([1.0, 2.0]))
        u = _sg(u=np.array([0.5]))
        p = _sg(
            A=np.array([[0.0, 1.0], [-2.0, -3.0]]),
            B=np.array([[0.0], [1.0]]),
            C=np.array([[1.0, 0.0]]),
            D=np.array([[0.0]]),
        )
        y_group = ss.compute_input_dep_outputs(np.array(0.0), x, _empty, u, p)
        assert NumpyBackend.asarray(y_group.y).item() == pytest.approx(1.0)

    def test_with_feedthrough(self, ss_system):
        from fly_ruler_std.blocks.continous.state_space import (
            StateSpace,
            _StateSpaceConfig,
        )

        ss = _add_block(
            ss_system, StateSpace, "ss", _StateSpaceConfig(xdim=1, udim=1, ydim=1)
        )
        x = _sg(x=np.array([0.0]))
        u = _sg(u=np.array([3.0]))
        p = _sg(
            A=np.array([[0.0]]),
            B=np.array([[0.0]]),
            C=np.array([[0.0]]),
            D=np.array([[2.0]]),
        )
        y_group = ss.compute_input_dep_outputs(np.array(0.0), x, _empty, u, p)
        assert NumpyBackend.asarray(y_group.y).item() == pytest.approx(6.0)

    def test_mimo_system(self, ss_system):
        from fly_ruler_std.blocks.continous.state_space import (
            StateSpace,
            _StateSpaceConfig,
        )

        ss = _add_block(
            ss_system, StateSpace, "ss", _StateSpaceConfig(xdim=2, udim=2, ydim=2)
        )
        x = _sg(x=np.array([1.0, 0.0]))
        u = _sg(u=np.array([1.0, 2.0]))
        p = _sg(A=np.eye(2), B=np.eye(2), C=np.eye(2), D=np.zeros((2, 2)))
        dx = ss.compute_derivatives(np.array(0.0), x, _empty, u, p)
        np.testing.assert_array_almost_equal(
            NumpyBackend.asarray(dx.x), np.array([2.0, 2.0])
        )
        y_group = ss.compute_input_dep_outputs(np.array(0.0), x, _empty, u, p)
        np.testing.assert_array_almost_equal(
            NumpyBackend.asarray(y_group.y), np.array([1.0, 0.0])
        )


class TestStateSpaceConfigValidation:
    def test_zero_xdim(self):
        from pydantic import ValidationError

        from fly_ruler_std.blocks.continous.state_space import _StateSpaceConfig

        with pytest.raises(ValidationError):
            _StateSpaceConfig(xdim=0, udim=1, ydim=1)
