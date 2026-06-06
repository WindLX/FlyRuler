"""Cross-backend consistency tests for FlyRuler CodeGen.

Tests that different backends (NumPy, JAX, CasADi) produce numerically
consistent results for the same model.

Each backend test is skipped if the library is not installed.

Run with:
    uv run pytest python/tests/test_codegen_backends.py -v
"""

from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core._core import PyCompiler
from fly_ruler_core.codegen import (
    CasADiCodeGen,
    CompiledModel,
    JAXCodeGen,
    NumPyCodeGen,
)

from .test_api_compliance import _NumpyMiniBackend  # noqa: E402


def _call_continuous(model):
    """Call continuous_fn with zero-filled vectors of correct sizes."""
    n_x = model._module.n_x
    n_xd = model._module.n_xd
    n_u = model._module.n_u
    n_p = model._module.n_p
    return model.continuous_fn(
        0.0,
        np.zeros(n_x),
        np.zeros(n_xd),
        np.zeros(n_u),
        np.zeros(n_p),
    )


def _call_continuous_with(model, *, x=None, u=None):
    """Call continuous_fn with specific x and u vectors."""
    n_x = model._module.n_x
    n_xd = model._module.n_xd
    n_u = model._module.n_u
    n_p = model._module.n_p
    return model.continuous_fn(
        0.0,
        np.zeros(n_x) if x is None else x,
        np.zeros(n_xd),
        np.zeros(n_u) if u is None else u,
        np.zeros(n_p),
    )


def _compile_with(backend_cls, builder: fr.PyIrBuilder) -> CompiledModel:
    """Compile a model with a specific codegen backend."""
    plan = PyCompiler.compile_from_builder(builder)
    gen = backend_cls()
    module = gen.generate(plan)
    return CompiledModel(module, plan, backend=_NumpyMiniBackend)


# =============================================================================
# Fixtures: simple models that work without installing target backend
# =============================================================================


def _make_identity_system():
    """Simple system: y = u."""

    @fr.system
    def S():
        u = fr.input("u", 1)
        fr.export(y=u)

    return S()


def _make_constant_system():
    """Constant output system: y = 5.0."""

    @fr.system
    def S():
        fr.export(y=5.0)

    return S()


def _make_spring_mass():
    """Spring-mass system with dynamics."""

    @fr.block
    def SM():
        x = fr.state("x", 1)
        v = fr.state("v", 1)
        f = fr.input("f", 1)
        fr.dynamics({x: v, v: f - 10.0 * x})
        fr.output("pos", x)

    @fr.system
    def S():
        u = fr.input("u", 1)
        sm = SM(key="sm")
        u >> sm.f
        fr.export(y=sm.pos)

    return S()


# =============================================================================
# Structure tests (no backend import needed)
# =============================================================================


class TestBackendSourceStructure:
    """Compare source structure across backends."""

    def test_all_backends_produce_compilable_python(self):
        """Generated source from all backends must be valid Python syntax."""
        builder = _make_identity_system()
        plan = PyCompiler.compile_from_builder(builder)

        for backend_cls in [NumPyCodeGen, JAXCodeGen, CasADiCodeGen]:
            gen = backend_cls()
            src = gen.generate_source(plan)
            compile(src, "<test>", "exec")


# =============================================================================
# Execution tests (require target backend libraries)
# =============================================================================


class TestBackendExecution:
    """Run models across backends and compare results."""

    def test_numpy_backend_runs(self):
        """Sanity: NumPy backend runs."""
        model = _compile_with(NumPyCodeGen, _make_identity_system())
        _, _, y, _ = _call_continuous_with(model, u=np.array([3.0]))
        np.testing.assert_allclose(y, np.array([3.0]))

    def test_jax_backend_runs(self):
        """JAX backend runs if jax is installed."""
        pytest.importorskip("jax")

        model = _compile_with(JAXCodeGen, _make_constant_system())
        _, _, y, _ = _call_continuous(model)
        np.testing.assert_allclose(y, np.array([5.0]))

    def test_jax_vs_numpy_identity(self):
        """JAX and NumPy produce same results for identity system."""
        pytest.importorskip("jax")

        builder = _make_identity_system()
        model_np = _compile_with(NumPyCodeGen, builder)
        model_jax = _compile_with(JAXCodeGen, builder)

        _, _, y_np, _ = _call_continuous_with(model_np, u=np.array([7.0]))
        _, _, y_jax, _ = _call_continuous_with(model_jax, u=np.array([7.0]))
        np.testing.assert_allclose(y_jax, y_np, rtol=1e-10)

    def test_jax_vs_numpy_spring_mass(self):
        """JAX and NumPy produce same results for spring-mass system."""
        pytest.importorskip("jax")

        builder = _make_spring_mass()
        model_np = _compile_with(NumPyCodeGen, builder)
        model_jax = _compile_with(JAXCodeGen, builder)

        x0 = np.array([1.0, 0.0])
        u0 = np.array([0.5])
        xdot_np, xdn_np, y_np, _ = _call_continuous_with(model_np, x=x0, u=u0)
        xdot_jax, xdn_jax, y_jax, _ = _call_continuous_with(model_jax, x=x0, u=u0)

        np.testing.assert_allclose(xdot_jax, xdot_np, rtol=1e-10)
        np.testing.assert_allclose(y_jax, y_np, rtol=1e-10)

    def _as_numpy(self, casadi_val):
        """Convert CasADi SX/DM to numpy array for numerical checks."""
        import casadi as ca

        return np.asarray(ca.DM(casadi_val)).flatten()

    def test_casadi_backend_runs(self):
        """CasADi backend runs if casadi is installed."""
        pytest.importorskip("casadi")

        model = _compile_with(CasADiCodeGen, _make_constant_system())
        _, _, y, _ = _call_continuous(model)
        np.testing.assert_allclose(self._as_numpy(y), np.array([5.0]))

    def test_casadi_vs_numpy_identity(self):
        """CasADi and NumPy produce same results for identity system."""
        pytest.importorskip("casadi")

        builder = _make_identity_system()
        model_np = _compile_with(NumPyCodeGen, builder)
        model_ca = _compile_with(CasADiCodeGen, builder)

        _, _, y_np, _ = _call_continuous_with(model_np, u=np.array([7.0]))
        _, _, y_ca, _ = _call_continuous_with(model_ca, u=np.array([7.0]))
        np.testing.assert_allclose(self._as_numpy(y_ca), y_np, rtol=1e-10)

    def test_casadi_vs_numpy_spring_mass(self):
        """CasADi and NumPy produce same results for spring-mass system."""
        pytest.importorskip("casadi")

        builder = _make_spring_mass()
        model_np = _compile_with(NumPyCodeGen, builder)
        model_ca = _compile_with(CasADiCodeGen, builder)

        x0 = np.array([1.0, 0.0])
        u0 = np.array([0.5])
        xdot_np, _, y_np, _ = _call_continuous_with(model_np, x=x0, u=u0)
        xdot_ca, _, y_ca, _ = _call_continuous_with(model_ca, x=x0, u=u0)

        np.testing.assert_allclose(self._as_numpy(xdot_ca), xdot_np, rtol=1e-10)
        np.testing.assert_allclose(self._as_numpy(y_ca), y_np, rtol=1e-10)
