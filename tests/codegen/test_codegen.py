"""
Tests for FlyRuler native code generation.

These tests verify that a CasADi-based CompiledModel can be converted to
a native C++ implementation whose outputs match the original Python closures.
"""

from __future__ import annotations

import numpy as np
import pytest
from fly_ruler_core import Compiler, CompilerSpec, System

from fly_ruler_std.backends import CasADiBackend, NumpyBackend
from fly_ruler_std.blocks.continous import StateSpace
from fly_ruler_std.codegen import CodegenConfig, NativeCompiledModel, codegen
from fly_ruler_std.integrator import RK4Integrator


@pytest.fixture
def casadi_ss_system():
    """Create a simple StateSpace system compiled with CasADiBackend."""
    system = System(CasADiBackend, name="ss_test")

    ss = system.add_block(
        StateSpace,
        name="plant",
        config=StateSpace.Config(xdim=2, udim=1, ydim=1),
    )

    system.add_input("control_input", dim=ss.u.dim)
    system.connect(system.control_input, ss.u)
    system.add_output("position", dim=ss.y.dim)
    system.connect(ss.y, system.position)

    model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(
        system
    )

    return model, ss, system


@pytest.fixture
def numeric_params(casadi_ss_system):
    """Numeric parameter values for the state-space model."""
    model, ss, _system = casadi_ss_system
    omega = 2.0
    zeta = 0.3

    A = np.array([[0.0, 1.0], [-(omega**2), -2 * zeta * omega]])
    B = np.array([[0.0], [1.0]])
    C = np.array([[1.0, 0.0]])
    D = np.array([[0.0]])

    p_casadi = model.build_p(
        {
            ss.A.path: A,
            ss.B.path: B,
            ss.C.path: C,
            ss.D.path: D,
        }
    )
    return CasADiBackend.to_numpy(p_casadi)


@pytest.fixture
def initial_state(casadi_ss_system):
    """Initial continuous state."""
    model, ss, _system = casadi_ss_system
    x_casadi = model.build_x({ss.x.path: np.array([1.0, 0.0])})
    return CasADiBackend.to_numpy(x_casadi)


@pytest.fixture
def initial_input(casadi_ss_system):
    """Initial system input."""
    model, _ss, system = casadi_ss_system
    u_casadi = model.build_u({system.control_input.path: 0.5})
    u = CasADiBackend.to_numpy(u_casadi)
    # Ensure 1-D array even for scalar inputs
    return np.atleast_1d(u)


class TestCodegenBasic:
    """Basic codegen functionality tests."""

    def test_codegen_returns_native_compiled_model(self, casadi_ss_system):
        """codegen() must return a NativeCompiledModel instance."""
        model, _ss, _system = casadi_ss_system
        native = codegen(model, CodegenConfig(batch_size=1))
        assert isinstance(native, NativeCompiledModel)

    def test_codegen_backend_is_numpy(self, casadi_ss_system):
        """The native model's backend must be NumpyBackend."""
        model, _ss, _system = casadi_ss_system
        native = codegen(model, CodegenConfig(batch_size=1))
        assert native.backend is NumpyBackend

    def test_codegen_continuous_fn_matches(
        self, casadi_ss_system, numeric_params, initial_state, initial_input
    ):
        """Native continuous_fn output must match the original CasADi model."""
        model, _ss, _system = casadi_ss_system
        native = codegen(model, CodegenConfig(batch_size=1))

        t = np.array(0.0)
        x = initial_state
        xd = np.zeros((model.layout.dimensions.n_discrete_states,))
        u = initial_input
        p = numeric_params

        x_dot_orig, xd_next_orig, y_orig, mon_orig = model.continuous_fn(t, x, xd, u, p)
        x_dot_native, xd_next_native, y_native, mon_native = native.continuous_fn(
            t, x, xd, u, p
        )

        np.testing.assert_allclose(
            np.asarray(CasADiBackend.to_numpy(x_dot_orig)).flatten(),
            np.asarray(x_dot_native).flatten(),
            rtol=1e-12,
            atol=1e-12,
        )
        np.testing.assert_allclose(
            np.asarray(CasADiBackend.to_numpy(y_orig)).flatten(),
            np.asarray(y_native).flatten(),
            rtol=1e-12,
            atol=1e-12,
        )

    def test_codegen_discrete_fn_matches(
        self, casadi_ss_system, numeric_params, initial_state, initial_input
    ):
        """Native discrete_fn output must match the original CasADi model."""
        model, _ss, _system = casadi_ss_system
        native = codegen(model, CodegenConfig(batch_size=1))

        t = np.array(0.0)
        x = initial_state
        xd = np.zeros((model.layout.dimensions.n_discrete_states,))
        u = initial_input
        p = numeric_params

        x_next_orig, xd_next_orig, y_orig, mon_orig = model.discrete_fn(t, x, xd, u, p)
        x_next_native, xd_next_native, y_native, mon_native = native.discrete_fn(
            t, x, xd, u, p
        )

        np.testing.assert_allclose(
            np.asarray(CasADiBackend.to_numpy(x_next_orig)).flatten(),
            np.asarray(x_next_native).flatten(),
            rtol=1e-12,
            atol=1e-12,
        )
        np.testing.assert_allclose(
            np.asarray(CasADiBackend.to_numpy(y_orig)).flatten(),
            np.asarray(y_native).flatten(),
            rtol=1e-12,
            atol=1e-12,
        )

    def test_codegen_constrain_fn_matches(
        self, casadi_ss_system, numeric_params, initial_state, initial_input
    ):
        """Native constrain_fn output must match the original CasADi model."""
        model, _ss, _system = casadi_ss_system
        native = codegen(model, CodegenConfig(batch_size=1))

        t = np.array(0.0)
        x = initial_state
        xd = np.zeros((model.layout.dimensions.n_discrete_states,))
        u = initial_input
        p = numeric_params

        x_c_orig = model.constrain_fn(t, x, xd, u, p)
        x_c_native = native.constrain_fn(t, x, xd, u, p)

        np.testing.assert_allclose(
            np.asarray(CasADiBackend.to_numpy(x_c_orig)).flatten(),
            np.asarray(x_c_native).flatten(),
            rtol=1e-12,
            atol=1e-12,
        )


class TestCodegenBatch:
    """Batch execution tests."""

    def test_codegen_batch_continuous_fn_matches(
        self, casadi_ss_system, numeric_params, initial_state, initial_input
    ):
        """Batch continuous_fn must match element-wise original calls."""
        model, _ss, _system = casadi_ss_system
        batch_size = 4
        native = codegen(model, CodegenConfig(vectorize=True, batch_size=batch_size))

        t = np.array(0.0)
        # Stack identical samples
        x_batch = np.tile(initial_state, (batch_size, 1))
        xd_batch = np.zeros((batch_size, model.layout.dimensions.n_discrete_states))
        u_batch = np.tile(initial_input, (batch_size, 1))
        p_batch = np.tile(numeric_params, (batch_size, 1))

        x_dot_b, xd_next_b, y_b, mon_b = native.continuous_fn(
            t, x_batch, xd_batch, u_batch, p_batch
        )

        assert x_dot_b.shape == (batch_size, 2)
        assert y_b.shape == (batch_size, 1)

        # Compare each batch element against the single-sample original
        for b in range(batch_size):
            x_dot_orig, _xd_next_orig, y_orig, _mon_orig = model.continuous_fn(
                t,
                initial_state,
                np.zeros((model.layout.dimensions.n_discrete_states,)),
                initial_input,
                numeric_params,
            )
            np.testing.assert_allclose(
                x_dot_b[b],
                NumpyBackend.asarray(x_dot_orig).flatten(),
                rtol=1e-12,
                atol=1e-12,
            )
            np.testing.assert_allclose(
                y_b[b],
                NumpyBackend.asarray(y_orig).flatten(),
                rtol=1e-12,
                atol=1e-12,
            )

    def test_codegen_batch_discrete_fn_matches(
        self, casadi_ss_system, numeric_params, initial_state, initial_input
    ):
        """Batch discrete_fn must match element-wise original calls."""
        model, _ss, _system = casadi_ss_system
        batch_size = 4
        native = codegen(model, CodegenConfig(vectorize=True, batch_size=batch_size))

        t = np.array(0.0)
        x_batch = np.tile(initial_state, (batch_size, 1))
        xd_batch = np.zeros((batch_size, model.layout.dimensions.n_discrete_states))
        u_batch = np.tile(initial_input, (batch_size, 1))
        p_batch = np.tile(numeric_params, (batch_size, 1))

        x_next_b, xd_next_b, y_b, mon_b = native.discrete_fn(
            t, x_batch, xd_batch, u_batch, p_batch
        )

        assert x_next_b.shape == (batch_size, 2)

        for b in range(batch_size):
            x_next_orig, _xd_next_orig, y_orig, _mon_orig = model.discrete_fn(
                t,
                initial_state,
                np.zeros((model.layout.dimensions.n_discrete_states,)),
                initial_input,
                numeric_params,
            )
            np.testing.assert_allclose(
                x_next_b[b],
                NumpyBackend.asarray(x_next_orig).flatten(),
                rtol=1e-12,
                atol=1e-12,
            )


class TestCodegenCache:
    """Cache behaviour tests."""

    def test_codegen_cache_hit(self, casadi_ss_system, tmp_path):
        """Second codegen of the same model must hit the cache."""
        model, _ss, _system = casadi_ss_system
        cache_dir = tmp_path / "cache"
        config = CodegenConfig(batch_size=1, cache_dir=cache_dir)

        native1 = codegen(model, config)
        assert not native1.build_info["cached"]

        native2 = codegen(model, config)
        assert native2.build_info["cached"]

    def test_codegen_rejects_non_casadi(self):
        """codegen must raise TypeError for non-CasADi backends."""
        system = System(NumpyBackend, name="numpy_test")
        model = Compiler(CompilerSpec(integrator_cls=RK4Integrator, dt=0.01)).compile(
            system
        )

        with pytest.raises(TypeError, match="CasADiBackend"):
            codegen(model)
