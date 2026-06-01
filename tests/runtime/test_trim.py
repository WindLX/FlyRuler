"""Tests for trim module."""

import numpy as np
import pytest

from fly_ruler_std.backends import CasADiBackend


@pytest.fixture
def ss_compiled_model():
    """Build a simple StateSpace compiled model with CasADiBackend."""
    from fly_ruler_core import Compiler, CompilerSpec, System

    from fly_ruler_std.blocks.continous.state_space import StateSpace
    from fly_ruler_std.integrator import EulerIntegrator

    system = System(CasADiBackend, name="trim_test")
    ss = system.add_block(
        StateSpace, name="ss", config=StateSpace.Config(xdim=2, udim=1, ydim=1)
    )
    system.add_input("u_in", dim=ss.u.dim)
    system.connect(system.u_in, ss.u)
    system.add_output("y_out", dim=ss.y.dim)
    system.connect(ss.y, system.y_out)
    model = Compiler(CompilerSpec(integrator_cls=EulerIntegrator, dt=0.1)).compile(
        system=system
    )
    return model


class TestTrimSpec:
    """Tests for TrimSpec creation and validation."""

    def test_default_spec(self):
        from fly_ruler_std.runtime.trim import TrimSpec

        spec = TrimSpec()
        assert spec.solver_name == "ipopt"
        assert spec.objective_weights == {"u": 1e-2, "x_dot": 1e-2}

    def test_state_value(self):
        from fly_ruler_std.runtime.trim import TrimSpec

        spec = TrimSpec(state_value={"Root.ss::x": 1.0})
        assert spec.state_value["Root.ss::x"] == 1.0

    def test_vector_constraint_values(self):
        from fly_ruler_std.runtime.trim import TrimSpec

        target = np.array([0.0, 1.0])
        spec = TrimSpec(
            state_value={"Root.ss::x": target},
            state_derivative={"Root.ss::x": np.zeros(2)},
            input_bounds={"Root::u_in": (np.array([-1.0]), np.array([1.0]))},
            param_value={"Root.ss::A": np.zeros((2, 2))},
        )

        np.testing.assert_allclose(spec.state_value["Root.ss::x"], target)
        np.testing.assert_allclose(spec.state_derivative["Root.ss::x"], np.zeros(2))

    def test_state_derivative(self):
        from fly_ruler_std.runtime.trim import TrimSpec

        spec = TrimSpec(state_derivative={"Root.ss::x": 0.0})
        assert spec.state_derivative["Root.ss::x"] == 0.0

    def test_bounds(self):
        from fly_ruler_std.runtime.trim import TrimSpec

        spec = TrimSpec(input_bounds={"Root::u_in": (-10.0, 10.0)})
        assert spec.input_bounds["Root::u_in"] == (-10.0, 10.0)

    def test_objective_weights_custom(self):
        from fly_ruler_std.runtime.trim import TrimSpec

        spec = TrimSpec(objective_weights={"u": 0.1, "x_dot": 0.5})
        assert spec.objective_weights["u"] == 0.1


class TestTrimSolverValidation:
    """Tests for TrimSolver key validation."""

    def test_invalid_state_key_raises(self, ss_compiled_model):
        from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

        spec = TrimSpec(state_value={"nonexistent_key": 0.0})
        with pytest.raises(KeyError, match="nonexistent_key"):
            TrimSolver(ss_compiled_model, spec)

    def test_valid_keys_ok(self, ss_compiled_model):
        from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

        spec = TrimSpec(
            state_derivative={k: 0.0 for k in ss_compiled_model.x_keys},
            input_value={"Root::u_in": 1.0},
            output_value={"Root::y_out": 0.0},
        )
        # Should not raise
        TrimSolver(ss_compiled_model, spec)

    def test_invalid_param_key_raises(self, ss_compiled_model):
        from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

        spec = TrimSpec(param_value={"nonexistent_param": 1.0})
        with pytest.raises(KeyError, match="nonexistent_param"):
            TrimSolver(ss_compiled_model, spec)

    def test_vector_constraints_ok(self, ss_compiled_model):
        from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

        spec = TrimSpec(
            state_derivative={ss_compiled_model.x_keys[0]: np.zeros(2)},
            state_bounds={ss_compiled_model.x_keys[0]: (np.array([-1.0, -1.0]), None)},
            initial_guess={ss_compiled_model.x_keys[0]: np.array([0.1, -0.1])},
        )

        TrimSolver(ss_compiled_model, spec)


class TestTrimSolverSolve:
    """Tests for TrimSolver.solve()."""

    def test_trim_with_fixed_input(self, ss_compiled_model):
        from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

        model = ss_compiled_model
        spec = TrimSpec(
            state_derivative={k: 0.0 for k in model.x_keys},
            input_value={"Root::u_in": 0.5},
        )
        solver = TrimSolver(model, spec)
        result = solver.solve(verbose=False)
        assert result.x_keys == model.x_keys
        assert result.u_keys == model.u_keys
        assert len(result.x_opt) == 2
        assert len(result.u_opt) == 1

    def test_trim_steady_zero(self, ss_compiled_model):
        from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

        model = ss_compiled_model
        spec = TrimSpec(
            state_derivative={k: 0.0 for k in model.x_keys},
        )
        solver = TrimSolver(model, spec)
        result = solver.solve(verbose=False)
        # Zero-param system: steady state is x=[0,0], u=0
        np.testing.assert_array_almost_equal(result.x_opt, np.zeros(2), decimal=1)
        np.testing.assert_array_almost_equal(result.u_opt, np.zeros(1), decimal=1)

    def test_input_bounds_respected(self, ss_compiled_model):
        from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

        model = ss_compiled_model
        spec = TrimSpec(
            state_derivative={k: 0.0 for k in model.x_keys},
            input_bounds={"Root::u_in": (-5.0, 5.0)},
        )
        solver = TrimSolver(model, spec)
        result = solver.solve(verbose=False)
        u_idx = model.u_keys.index("Root::u_in")
        assert -5.0 <= result.u_opt[u_idx] <= 5.0

    def test_initial_guess(self, ss_compiled_model):
        from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

        model = ss_compiled_model
        spec = TrimSpec(
            state_derivative={k: 0.0 for k in model.x_keys},
            initial_guess={model.x_keys[0]: 0.5},
        )
        solver = TrimSolver(model, spec)
        result = solver.solve(verbose=False)
        assert result.x_opt is not None

    def test_vector_state_derivative_constraint_solves(self, ss_compiled_model):
        from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

        model = ss_compiled_model
        spec = TrimSpec(
            state_derivative={model.x_keys[0]: np.zeros(2)},
            input_bounds={"Root::u_in": (np.array([-5.0]), np.array([5.0]))},
        )

        result = TrimSolver(model, spec).solve(verbose=False)
        assert len(result.x_opt) == 2

    def test_result_repr(self, ss_compiled_model):
        from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

        model = ss_compiled_model
        spec = TrimSpec(state_derivative={k: 0.0 for k in model.x_keys})
        solver = TrimSolver(model, spec)
        result = solver.solve(verbose=False)
        repr_str = repr(result)
        assert "TrimResult" in repr_str

    def test_non_casadi_backend_raises(self):
        from fly_ruler_core import Compiler, CompilerSpec, System

        from fly_ruler_std.backends import NumpyBackend
        from fly_ruler_std.blocks.continous.state_space import StateSpace
        from fly_ruler_std.integrator import EulerIntegrator
        from fly_ruler_std.runtime.trim import TrimSolver, TrimSpec

        system = System(NumpyBackend, name="bad")
        ss = system.add_block(
            StateSpace, name="ss", config=StateSpace.Config(xdim=1, udim=1, ydim=1)
        )
        system.add_input("u_in", dim=ss.u.dim)
        system.connect(system.u_in, ss.u)
        model = Compiler(CompilerSpec(integrator_cls=EulerIntegrator, dt=0.1)).compile(
            system=system
        )
        with pytest.raises(TypeError, match="CasADiBackend"):
            TrimSolver(model, TrimSpec())
