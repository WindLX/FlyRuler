"""Tests for runtime linearization tool."""

from __future__ import annotations

import numpy as np
import pytest
from fly_ruler_core import System
from fly_ruler_core.compiler import Compiler, CompilerSpec

from fly_ruler_std.backends import CasADiBackend
from fly_ruler_std.blocks.continous.state_space import (
    StateSpace,
    _StateSpaceConfig,
)
from fly_ruler_std.integrator import EulerIntegrator
from fly_ruler_std.runtime.linearize import (
    LinearizationSolver,
    LinearizationSpec,
)


@pytest.fixture
def linear_system_model():
    """Build a 2-state SISO system and return (model, key_map)."""
    system = System(CasADiBackend, name="test_lin")
    ss_block = system.add_block(
        StateSpace, "ss", _StateSpaceConfig(xdim=2, udim=1, ydim=1)
    )
    system.add_input("u_cmd", dim=ss_block.u.dim)
    system.connect(system.u_cmd, ss_block.u)
    system.add_output("y_out", dim=ss_block.y.dim)
    system.connect(ss_block.y, system.y_out)

    spec = CompilerSpec(integrator_cls=EulerIntegrator, dt=0.01)
    compiler = Compiler(spec)
    model = compiler.compile(system)

    p_keys = {k.split("::")[-1]: k for k in model.p_keys}
    return model, {
        "x": model.x_keys[0],
        "u": model.u_keys[0],
        "y": model.y_keys[0],
        "A": p_keys["A"],
        "B": p_keys["B"],
        "C": p_keys["C"],
        "D": p_keys["D"],
    }


class TestLinearizationBasic:
    """Basic linearization correctness."""

    def test_origin_op_point(self, linear_system_model):
        model, km = linear_system_model
        spec = LinearizationSpec(
            x_op={km["x"]: [0.0, 0.0]},
            u_op={km["u"]: [0.0]},
            y_keys=[km["y"]],
            p_override={
                km["A"]: [[0.0, 1.0], [-2.0, -3.0]],
                km["B"]: [[0.0], [1.0]],
                km["C"]: [[1.0, 0.0]],
                km["D"]: [[0.0]],
            },
        )
        solver = LinearizationSolver(model, spec)
        result = solver.solve()

        assert result.success
        np.testing.assert_allclose(result.A, [[0.0, 1.0], [-2.0, -3.0]], atol=1e-10)
        np.testing.assert_allclose(result.B, [[0.0], [1.0]], atol=1e-10)
        np.testing.assert_allclose(result.C, [[1.0, 0.0]], atol=1e-10)
        np.testing.assert_allclose(result.D, [[0.0]], atol=1e-10)
        assert result.dt == pytest.approx(0.01)
        assert result.num_states == 2
        assert result.num_inputs == 1
        assert result.num_outputs == 1

    def test_top_level_variable_names_are_supported(self, linear_system_model):
        model, _km = linear_system_model
        spec = LinearizationSpec(
            x_op={"x": [0.0, 0.0]},
            u_op={"u_cmd": [0.0]},
            y_keys=["y_out"],
            p_override={
                "A": [[0.0, 1.0], [-2.0, -3.0]],
                "B": [[0.0], [1.0]],
                "C": [[1.0, 0.0]],
                "D": [[0.0]],
            },
        )
        result = LinearizationSolver(model, spec).solve()

        np.testing.assert_allclose(result.A, [[0.0, 1.0], [-2.0, -3.0]], atol=1e-10)
        np.testing.assert_allclose(result.B, [[0.0], [1.0]], atol=1e-10)
        np.testing.assert_allclose(result.C, [[1.0, 0.0]], atol=1e-10)
        np.testing.assert_allclose(result.D, [[0.0]], atol=1e-10)
        assert result.x_keys == model.x_keys
        assert result.u_keys == model.u_keys
        assert result.y_keys == model.y_keys

    def test_non_zero_op_point(self, linear_system_model):
        """Same linear system → same A, B, C, D regardless of op point."""
        model, km = linear_system_model
        spec = LinearizationSpec(
            x_op={km["x"]: [1.0, 0.5]},
            u_op={km["u"]: [2.0]},
            y_keys=[km["y"]],
            p_override={
                km["A"]: [[0.0, 1.0], [-2.0, -3.0]],
                km["B"]: [[0.0], [1.0]],
                km["C"]: [[1.0, 0.0]],
                km["D"]: [[0.0]],
            },
        )
        result = LinearizationSolver(model, spec).solve()
        np.testing.assert_allclose(result.A, [[0.0, 1.0], [-2.0, -3.0]], atol=1e-10)

    def test_param_defaults_are_used_for_missing_overrides(self, linear_system_model):
        """Missing p_override entries should come from model param defaults."""
        model, km = linear_system_model
        spec = LinearizationSpec(
            x_op={km["x"]: [0.0, 0.0]},
            u_op={km["u"]: [0.0]},
            y_keys=[km["y"]],
            p_override={
                km["A"]: [[0.0, 1.0], [-2.0, -3.0]],
                km["B"]: [[0.0], [1.0]],
            },
        )
        result = LinearizationSolver(model, spec).solve()

        np.testing.assert_allclose(result.A, [[0.0, 1.0], [-2.0, -3.0]], atol=1e-10)
        np.testing.assert_allclose(result.B, [[0.0], [1.0]], atol=1e-10)
        np.testing.assert_allclose(result.C, [[1.0, 0.0]], atol=1e-10)
        np.testing.assert_allclose(result.D, [[0.0]], atol=1e-10)

    def test_output_channels_are_recorded(self, linear_system_model):
        """y_op and x_dot_op should be computed."""
        model, km = linear_system_model
        spec = LinearizationSpec(
            x_op={km["x"]: [0.0, 0.0]},
            u_op={km["u"]: [0.0]},
            y_keys=[km["y"]],
            p_override={
                km["A"]: [[0.0, 1.0], [-2.0, -3.0]],
                km["B"]: [[0.0], [1.0]],
                km["C"]: [[1.0, 0.0]],
                km["D"]: [[0.0]],
            },
        )
        result = LinearizationSolver(model, spec).solve()
        assert result.y_op.shape == (1,)
        assert result.x_dot_op.shape == (2,)

    def test_mimo_system(self):
        """2-state, 2-input, 2-output system."""
        system = System(CasADiBackend, name="test_mimo")
        config = _StateSpaceConfig(xdim=2, udim=2, ydim=2)
        ss_block = system.add_block(StateSpace, "ss", config)
        system.add_input("u_cmd", dim=ss_block.u.dim)
        system.connect(system.u_cmd, ss_block.u)
        system.add_output("y_out", dim=ss_block.y.dim)
        system.connect(ss_block.y, system.y_out)

        spec = CompilerSpec(integrator_cls=EulerIntegrator, dt=0.01)
        model = Compiler(spec).compile(system)

        x_key = model.x_keys[0]
        u_key = model.u_keys[0]
        y_key = model.y_keys[0]
        p_keys = {k.split("::")[-1]: k for k in model.p_keys}

        lin_spec = LinearizationSpec(
            x_op={x_key: [0.0, 0.0]},
            u_op={u_key: [0.0, 0.0]},
            y_keys=[y_key],
            p_override={
                p_keys["A"]: np.eye(2),
                p_keys["B"]: np.eye(2),
                p_keys["C"]: np.eye(2),
                p_keys["D"]: np.zeros((2, 2)),
            },
        )
        result = LinearizationSolver(model, lin_spec).solve()
        assert result.A.shape == (2, 2)
        assert result.B.shape == (2, 2)
        assert result.C.shape == (2, 2)
        assert result.D.shape == (2, 2)


class TestKeyValidation:
    """Input validation tests."""

    def test_invalid_x_key_raises(self, linear_system_model):
        model, km = linear_system_model
        spec = LinearizationSpec(x_op={"nonexistent": [0.0]})
        with pytest.raises(KeyError, match="nonexistent"):
            LinearizationSolver(model, spec)

    def test_invalid_u_key_raises(self, linear_system_model):
        model, km = linear_system_model
        spec = LinearizationSpec(u_op={"nonexistent": [0.0]})
        with pytest.raises(KeyError, match="nonexistent"):
            LinearizationSolver(model, spec)

    def test_invalid_p_override_raises(self, linear_system_model):
        model, km = linear_system_model
        spec = LinearizationSpec(
            x_op={km["x"]: [0.0, 0.0]},
            u_op={km["u"]: [0.0]},
            p_override={"nonexistent": 0.0},
        )
        with pytest.raises(KeyError, match="nonexistent"):
            LinearizationSolver(model, spec)

    def test_state_mapping_same_key_raises(self):
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            LinearizationSpec(state_mapping={"x": "x"})


class TestStateSelection:
    """Subset selection tests."""

    def test_select_subset_of_inputs(self, linear_system_model):
        model, km = linear_system_model
        spec = LinearizationSpec(
            x_op={km["x"]: [0.0, 0.0]},
            u_op={km["u"]: [0.0]},
            u_keys=[km["u"]],
            y_keys=[],
            p_override={
                km["A"]: [[0.0, 1.0], [-2.0, -3.0]],
                km["B"]: [[0.0], [1.0]],
                km["C"]: [[1.0, 0.0]],
                km["D"]: [[0.0]],
            },
        )
        result = LinearizationSolver(model, spec).solve()
        assert result.B.shape == (2, 1)


class TestResultContainer:
    def test_properties(self, linear_system_model):
        model, km = linear_system_model
        spec = LinearizationSpec(
            x_op={km["x"]: [0.0, 0.0]},
            u_op={km["u"]: [0.0]},
            y_keys=[km["y"]],
            p_override={
                km["A"]: [[0.0, 1.0], [-2.0, -3.0]],
                km["B"]: [[0.0], [1.0]],
                km["C"]: [[1.0, 0.0]],
                km["D"]: [[0.0]],
            },
        )
        result = LinearizationSolver(model, spec).solve()
        assert result.num_states == 2
        assert result.num_inputs == 1
        assert result.num_outputs == 1
        assert not result.use_state_transform
        assert result.T is None

    def test_repr(self, linear_system_model):
        model, km = linear_system_model
        spec = LinearizationSpec(
            x_op={km["x"]: [0.0, 0.0]},
            u_op={km["u"]: [0.0]},
            y_keys=[km["y"]],
            p_override={
                km["A"]: [[0.0, 1.0], [-2.0, -3.0]],
                km["B"]: [[0.0], [1.0]],
                km["C"]: [[1.0, 0.0]],
                km["D"]: [[0.0]],
            },
        )
        result = LinearizationSolver(model, spec).solve()
        r = repr(result)
        assert "STANDARD" in r
        assert "nx=2" in r
        assert "nu=1" in r
        assert "ny=1" in r


class TestLinearizationSpecValidation:
    def test_default_values(self):
        spec = LinearizationSpec()
        assert spec.x_op == {}
        assert spec.u_op == {}
        assert spec.x_keys is None
        assert spec.u_keys is None
        assert spec.y_keys is None
        assert spec.state_mapping == {}
        assert spec.p_override == {}

    def test_partial_op_point(self):
        """Unspecified dimensions default to zero."""
        spec = LinearizationSpec(
            x_op={"a": [1.0]},
            u_op={"b": 2.0},
        )
        assert spec.x_op["a"] == [1.0]
        assert spec.u_op["b"] == 2.0

    def test_state_mapping_validation(self):
        spec = LinearizationSpec(state_mapping={"x1": "y1", "x2": "y2"})
        assert len(spec.state_mapping) == 2

    def test_p_override_accepts_nested_lists(self):
        spec = LinearizationSpec(p_override={"M": [[1.0, 2.0], [3.0, 4.0]]})
        assert spec.p_override["M"] == [[1.0, 2.0], [3.0, 4.0]]
