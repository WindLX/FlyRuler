"""Tests for actuator blocks: SimpleActuator."""

import numpy as np
import pytest

from fly_ruler_std.backends import NumpyBackend

from .conftest import _add_block, _empty, _sg  # noqa: F401

# ============================================================================
# SimpleActuator — definition
# ============================================================================


class TestSimpleActuatorDefinition:
    def test_definition(self):
        from fly_ruler_std.blocks.actuator.simple import (
            SimpleActuator,
            _SimpleActuatorConfig,
        )

        config = _SimpleActuatorConfig(adim=2, is_trim=False)
        definition = SimpleActuator.define(config)
        assert "command" in definition.inputs
        assert "position_out" in definition.outputs
        assert "position" in definition.states
        assert definition.inputs["command"].dim == (2,)

    def test_trim_mode_definition(self):
        from fly_ruler_std.blocks.actuator.simple import (
            SimpleActuator,
            _SimpleActuatorConfig,
        )

        config = _SimpleActuatorConfig(adim=2, is_trim=True)
        definition = SimpleActuator.define(config)
        assert definition.inputs["command"].dim == (2,)
        assert "position" in definition.states

    def test_adim_params_have_correct_shape(self):
        from fly_ruler_std.blocks.actuator.simple import (
            SimpleActuator,
            _SimpleActuatorConfig,
        )

        config = _SimpleActuatorConfig(adim=3, is_trim=False)
        definition = SimpleActuator.define(config)
        assert definition.params["gain"].dim == (3,)
        assert definition.params["rate_limit"].dim == (3,)
        assert definition.params["position_lower"].dim == (3,)
        assert definition.params["position_upper"].dim == (3,)

    def test_has_all_required_params(self):
        from fly_ruler_std.blocks.actuator.simple import (
            SimpleActuator,
            _SimpleActuatorConfig,
        )

        config = _SimpleActuatorConfig(adim=1, is_trim=False)
        definition = SimpleActuator.define(config)
        assert "gain" in definition.params
        assert "rate_limit" in definition.params
        assert "position_lower" in definition.params
        assert "position_upper" in definition.params
        assert "initial_position" in definition.params


# ============================================================================
# SimpleActuator — compute
# ============================================================================


class TestSimpleActuatorCompute:
    def test_trim_mode(self, system):
        from fly_ruler_std.blocks.actuator.simple import (
            SimpleActuator,
            _SimpleActuatorConfig,
        )

        act = _add_block(
            system, SimpleActuator, "act", _SimpleActuatorConfig(adim=1, is_trim=True)
        )
        x = _sg(position=np.array([0.0]))
        u = _sg(command=np.array([1.0]))
        p = _sg(
            gain=np.array([2.0]),
            rate_limit=np.array([10.0]),
            position_lower=np.array([-5.0]),
            position_upper=np.array([5.0]),
            initial_position=np.array([0.0]),
        )
        result = act.forward(np.array(0.0), x, _empty, u, p)
        assert NumpyBackend.asarray(result.x_dot.position).item() == pytest.approx(2.0)

    def test_non_trim_mode(self, system):
        from fly_ruler_std.blocks.actuator.simple import (
            SimpleActuator,
            _SimpleActuatorConfig,
        )

        act = _add_block(
            system, SimpleActuator, "act", _SimpleActuatorConfig(adim=1, is_trim=False)
        )
        x = _sg(position=np.array([0.0]))
        u = _sg(command=np.array([3.0]))
        p = _sg(
            gain=np.array([2.0]),
            rate_limit=np.array([1.0]),
            position_lower=np.array([-5.0]),
            position_upper=np.array([2.0]),
            initial_position=np.array([0.0]),
        )
        result = act.forward(np.array(0.0), x, _empty, u, p)
        assert NumpyBackend.asarray(result.x_dot.position).item() == pytest.approx(1.0)

    def test_output_is_position(self, system):
        from fly_ruler_std.blocks.actuator.simple import (
            SimpleActuator,
            _SimpleActuatorConfig,
        )

        act = _add_block(
            system, SimpleActuator, "act", _SimpleActuatorConfig(adim=1, is_trim=False)
        )
        x = _sg(position=np.array([0.75]))
        u = _sg(command=np.array([0.0]))
        p = _sg(
            gain=np.array([1.0]),
            rate_limit=np.array([10.0]),
            position_lower=np.array([-5.0]),
            position_upper=np.array([5.0]),
            initial_position=np.array([0.0]),
        )
        result = act.forward(np.array(0.0), x, _empty, u, p)
        assert NumpyBackend.asarray(result.y.position_out).item() == pytest.approx(0.75)

    def test_vector(self, system):
        from fly_ruler_std.blocks.actuator.simple import (
            SimpleActuator,
            _SimpleActuatorConfig,
        )

        act = _add_block(
            system, SimpleActuator, "act", _SimpleActuatorConfig(adim=2, is_trim=True)
        )
        x = _sg(position=np.array([0.0, 0.0]))
        u = _sg(command=np.array([1.0, -1.0]))
        p = _sg(
            gain=np.array([3.0, 3.0]),
            rate_limit=np.array([10.0, 10.0]),
            position_lower=np.array([-5.0, -5.0]),
            position_upper=np.array([5.0, 5.0]),
            initial_position=np.array([0.0, 0.0]),
        )
        result = act.forward(np.array(0.0), x, _empty, u, p)
        np.testing.assert_array_almost_equal(
            NumpyBackend.asarray(result.x_dot.position), np.array([3.0, -3.0])
        )


# ============================================================================
# SimpleActuator — config validation
# ============================================================================


class TestSimpleActuatorConfigValidation:
    def test_zero_dim(self):
        from pydantic import ValidationError

        from fly_ruler_std.blocks.actuator.simple import _SimpleActuatorConfig

        with pytest.raises(ValidationError):
            _SimpleActuatorConfig(adim=0, is_trim=False)

    def test_negative_dim(self):
        from pydantic import ValidationError

        from fly_ruler_std.blocks.actuator.simple import _SimpleActuatorConfig

        with pytest.raises(ValidationError):
            _SimpleActuatorConfig(adim=-1, is_trim=False)
