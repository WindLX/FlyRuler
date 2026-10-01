"""Cross-backend consistency tests for FlyRuler CodeGen.

Tests that different backends (NumPy, JAX, CasADi) produce numerically
consistent results for the same model.

Each backend test is skipped if the library is not installed.

Run with:
    uv run pytest python/tests/test_codegen_backends.py -v
"""

from __future__ import annotations

import importlib.util
from functools import partial

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core import CompiledModel
from fly_ruler_core._core import PyCompiler
from fly_ruler_core.codegen.python import PythonBackend, PythonModuleGenerator

from .test_api_compliance import _NumpyMiniBackend  # noqa: E402

NumPyGenerator = partial(PythonModuleGenerator, PythonBackend.NUMPY)
CasADiGenerator = partial(PythonModuleGenerator, PythonBackend.CASADI)
JAXGenerator = partial(PythonModuleGenerator, PythonBackend.JAX)

_MISSING_NUMERIC_BACKEND = (
    importlib.util.find_spec("jax") is None
    or importlib.util.find_spec("casadi") is None
)
_REQUIRES_ALL_BACKENDS = pytest.mark.skipif(
    _MISSING_NUMERIC_BACKEND,
    reason="cross-backend numerical tests require JAX and CasADi",
)


def _call_continuous(model):
    """Call continuous_fn with zero-filled vectors of correct sizes."""
    n_x = model.module.n_x
    n_xd = model.module.n_xd
    n_u = model.module.n_u
    n_p = model.module.n_p
    return model.continuous_fn(
        0.0,
        np.zeros(n_x),
        np.zeros(n_xd),
        np.zeros(n_u),
        np.zeros(n_p),
    )


def _call_continuous_with(model, *, x=None, u=None):
    """Call continuous_fn with specific x and u vectors."""
    n_x = model.module.n_x
    n_xd = model.module.n_xd
    n_u = model.module.n_u
    n_p = model.module.n_p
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
    module = gen.compile(plan)
    return CompiledModel(module, plan, backend=_NumpyMiniBackend.as_backend())


def _rollout_xs(model: CompiledModel, x0, u0, *, steps: int) -> list[object]:
    """Roll a single-step discrete_fn forward in Python for test comparisons."""
    x = x0
    xd = model.xd.build()
    p = model.p.build()
    xs: list[object] = []
    for step in range(steps):
        x, xd, _y, _effects = model.discrete_fn(step * model.dt, x, xd, u0, p)
        xs.append(x)
    return xs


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
        sm = SM(name="sm")
        u >> sm.f
        fr.export(y=sm.pos)

    return S()


def _make_so3_rotor_system():
    """SO3 rotor with tangent-rate input."""

    @fr.block
    def Rotor():
        q = fr.state("q", (4,), manifold="SO3")
        omega = fr.input("omega", 3)
        fr.dynamics({q: omega})
        fr.output("q_out", q)

    @fr.system
    def S():
        w = fr.input("omega", 3)
        r = Rotor(name="r")
        fr.connect(w, r.omega)
        fr.export(q_out=r.q_out)

    return S()


def _make_so3_matrix_rotor_system():
    """SO3 rotation-matrix state with tangent-rate input."""

    @fr.block
    def Rotor():
        rotation_matrix = fr.state("rotation_matrix", (3, 3), manifold="SO3")
        omega = fr.input("omega", 3)
        fr.dynamics({rotation_matrix: omega})
        fr.output("rotation_matrix_out", rotation_matrix)

    @fr.system
    def S():
        omega = fr.input("omega", 3)
        rotor = Rotor(name="rotor")
        omega >> rotor.omega
        fr.export(rotation_matrix=rotor.rotation_matrix_out)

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

        for backend_cls in [NumPyGenerator, JAXGenerator, CasADiGenerator]:
            gen = backend_cls()
            src = gen._render_source(plan)
            compile(src, "<test>", "exec")


# =============================================================================
# Execution tests (require target backend libraries)
# =============================================================================


class TestBackendExecution:
    """Run models across backends and compare results."""

    def test_numpy_backend_runs(self):
        """Sanity: NumPy backend runs."""
        model = _compile_with(NumPyGenerator, _make_identity_system())
        _, _, y, _ = _call_continuous_with(model, u=np.array([3.0]))
        np.testing.assert_allclose(y, np.array([3.0]))

    def test_jax_backend_runs(self):
        """JAX backend runs if jax is installed."""
        pytest.importorskip("jax")

        model = _compile_with(JAXGenerator, _make_constant_system())
        _, _, y, _ = _call_continuous(model)
        np.testing.assert_allclose(y, np.array([5.0]))

    def test_jax_vs_numpy_identity(self):
        """JAX and NumPy produce same results for identity system."""
        pytest.importorskip("jax")

        builder = _make_identity_system()
        model_np = _compile_with(NumPyGenerator, builder)
        model_jax = _compile_with(JAXGenerator, builder)

        _, _, y_np, _ = _call_continuous_with(model_np, u=np.array([7.0]))
        _, _, y_jax, _ = _call_continuous_with(model_jax, u=np.array([7.0]))
        np.testing.assert_allclose(y_jax, y_np, rtol=1e-10)

    def test_jax_vs_numpy_spring_mass(self):
        """JAX and NumPy produce same results for spring-mass system."""
        pytest.importorskip("jax")

        builder = _make_spring_mass()
        model_np = _compile_with(NumPyGenerator, builder)
        model_jax = _compile_with(JAXGenerator, builder)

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

        model = _compile_with(CasADiGenerator, _make_constant_system())
        _, _, y, _ = _call_continuous(model)
        np.testing.assert_allclose(self._as_numpy(y), np.array([5.0]))

    def test_casadi_vs_numpy_identity(self):
        """CasADi and NumPy produce same results for identity system."""
        pytest.importorskip("casadi")

        builder = _make_identity_system()
        model_np = _compile_with(NumPyGenerator, builder)
        model_ca = _compile_with(CasADiGenerator, builder)

        _, _, y_np, _ = _call_continuous_with(model_np, u=np.array([7.0]))
        _, _, y_ca, _ = _call_continuous_with(model_ca, u=np.array([7.0]))
        np.testing.assert_allclose(self._as_numpy(y_ca), y_np, rtol=1e-10)

    def test_casadi_vs_numpy_spring_mass(self):
        """CasADi and NumPy produce same results for spring-mass system."""
        pytest.importorskip("casadi")

        builder = _make_spring_mass()
        model_np = _compile_with(NumPyGenerator, builder)
        model_ca = _compile_with(CasADiGenerator, builder)

        x0 = np.array([1.0, 0.0])
        u0 = np.array([0.5])
        xdot_np, _, y_np, _ = _call_continuous_with(model_np, x=x0, u=u0)
        xdot_ca, _, y_ca, _ = _call_continuous_with(model_ca, x=x0, u=u0)

        np.testing.assert_allclose(self._as_numpy(xdot_ca), xdot_np, rtol=1e-10)
        np.testing.assert_allclose(self._as_numpy(y_ca), y_np, rtol=1e-10)

    def test_projected_so3_numpy_casadi_jax_match(self):
        """Projected SO3 integration is backend-consistent."""
        pytest.importorskip("casadi")
        pytest.importorskip("jax")

        import casadi as ca

        plan = PyCompiler.compile_from_builder(_make_so3_rotor_system())
        modules = {
            "numpy": NumPyGenerator().compile(plan, so3_integrator="projected"),
            "casadi": CasADiGenerator().compile(plan, so3_integrator="projected"),
            "jax": JAXGenerator().compile(plan, so3_integrator="projected"),
        }

        x0 = np.array([1.0, 0.0, 0.0, 0.0])
        xd0 = np.zeros(0)
        u0 = np.array([0.1, -0.2, 0.3])
        p0 = np.zeros(0)

        expected = modules["numpy"].discrete_fn(0.0, x0, xd0, u0, p0)[0]
        casadi_x = modules["casadi"].discrete_fn(0.0, x0, xd0, u0, p0)[0]
        jax_x = modules["jax"].discrete_fn(0.0, x0, xd0, u0, p0)[0]

        np.testing.assert_allclose(
            np.asarray(ca.DM(casadi_x)).flatten(), expected, rtol=1e-10
        )
        np.testing.assert_allclose(np.asarray(jax_x), expected, rtol=1e-6, atol=5e-8)
        assert abs(np.linalg.norm(expected) - 1.0) < 2e-9

    @pytest.mark.parametrize("so3_integrator", ["rkmk", "projected"])
    def test_so3_matrix_numpy_casadi_jax_match(self, so3_integrator):
        """Rotation-matrix SO3 integration is backend-consistent."""
        pytest.importorskip("casadi")
        pytest.importorskip("jax")

        import casadi as ca

        plan = PyCompiler.compile_from_builder(_make_so3_matrix_rotor_system())
        modules = {
            "numpy": NumPyGenerator().compile(plan, so3_integrator=so3_integrator),
            "casadi": CasADiGenerator().compile(plan, so3_integrator=so3_integrator),
            "jax": JAXGenerator().compile(plan, so3_integrator=so3_integrator),
        }
        x0 = np.eye(3).reshape(-1)
        xd0 = np.zeros(0)
        u0 = np.array([0.1, -0.2, 0.3])
        p0 = np.zeros(0)

        expected = modules["numpy"].discrete_fn(0.0, x0, xd0, u0, p0)[0]
        casadi_x = modules["casadi"].discrete_fn(0.0, x0, xd0, u0, p0)[0]
        jax_x = modules["jax"].discrete_fn(0.0, x0, xd0, u0, p0)[0]

        np.testing.assert_allclose(
            np.asarray(ca.DM(casadi_x)).flatten(), expected, rtol=1e-9, atol=1e-10
        )
        np.testing.assert_allclose(np.asarray(jax_x), expected, rtol=1e-6, atol=5e-8)

    @pytest.mark.parametrize(
        ("builder", "x0"),
        [
            (_make_so3_rotor_system, np.array([1.0, 0.0, 0.0, 0.0])),
            (_make_so3_matrix_rotor_system, np.eye(3).reshape(-1)),
        ],
    )
    @pytest.mark.parametrize("so3_integrator", ["rkmk", "projected"])
    def test_so3_zero_rate_casadi_jacobian_is_finite(self, builder, x0, so3_integrator):
        """Zero tangent rates must not poison CasADi derivatives."""
        ca = pytest.importorskip("casadi")
        plan = PyCompiler.compile_from_builder(builder())

        casadi_module = CasADiGenerator().compile(plan, so3_integrator=so3_integrator)
        u_symbol = ca.SX.sym("u", 3)
        x_next = casadi_module.discrete_fn(0.0, x0, np.zeros(0), u_symbol, np.zeros(0))[
            0
        ]
        jacobian_fn = ca.Function(
            "so3_zero_rate_jacobian", [u_symbol], [ca.jacobian(x_next, u_symbol)]
        )
        assert np.isfinite(np.asarray(jacobian_fn(np.zeros(3)))).all()

    @pytest.mark.parametrize(
        ("builder", "x0"),
        [
            (_make_so3_rotor_system, np.array([1.0, 0.0, 0.0, 0.0])),
            (_make_so3_matrix_rotor_system, np.eye(3).reshape(-1)),
        ],
    )
    @pytest.mark.parametrize("so3_integrator", ["rkmk", "projected"])
    def test_so3_zero_rate_jax_jacobian_is_finite(self, builder, x0, so3_integrator):
        """Zero tangent rates must not poison JAX derivatives."""
        jax = pytest.importorskip("jax")
        jnp = pytest.importorskip("jax.numpy")
        plan = PyCompiler.compile_from_builder(builder())
        jax_module = JAXGenerator().compile(plan, so3_integrator=so3_integrator)

        def step(u):
            return jax_module.discrete_fn(
                0.0, jnp.asarray(x0), jnp.zeros(0), u, jnp.zeros(0)
            )[0]

        assert np.isfinite(np.asarray(jax.jacfwd(step)(jnp.zeros(3)))).all()

    def test_casadi_vs_numpy_row_major_reshape(self):
        """CasADi reshape must preserve NumPy/FlyRuler row-major semantics."""
        pytest.importorskip("casadi")

        @fr.block
        def B():
            z = fr.input("z", 6)
            matrix = fr.math.reshape(z[0:4], (2, 2))
            vector = z[4:6]
            fr.output("y", matrix @ vector)

        @fr.system
        def S():
            z = fr.input("z", 6)
            b = B(name="b")
            z >> b.z
            fr.export(y=b.y)

        builder = S()
        model_np = _compile_with(NumPyGenerator, builder)
        model_ca = _compile_with(CasADiGenerator, builder)

        # row-major reshape([1, 2, 3, 4], (2, 2)) == [[1, 2], [3, 4]]
        # [[1, 2], [3, 4]] @ [10, 100] == [210, 430]
        u0 = np.array([1.0, 2.0, 3.0, 4.0, 10.0, 100.0])
        _, _, y_np, _ = _call_continuous_with(model_np, u=u0)
        _, _, y_ca, _ = _call_continuous_with(model_ca, u=u0)

        np.testing.assert_allclose(y_np, np.array([210.0, 430.0]))
        np.testing.assert_allclose(self._as_numpy(y_ca), y_np, rtol=1e-10)

    def test_casadi_vs_numpy_signal_matrix_rows(self):
        """CasADi matrix op must not transpose signal-composed row data."""
        pytest.importorskip("casadi")

        @fr.block
        def B():
            z = fr.input("z", 9)
            matrix = fr.math.matrix(
                [
                    [z[0], z[1], z[2]],
                    [z[3], z[4], z[5]],
                ]
            )
            vector = z[6:9]
            fr.output("y", matrix @ vector)

        @fr.system
        def S():
            z = fr.input("z", 9)
            b = B(name="b")
            z >> b.z
            fr.export(y=b.y)

        builder = S()
        model_np = _compile_with(NumPyGenerator, builder)
        model_ca = _compile_with(CasADiGenerator, builder)

        # [[1, 2, 3], [4, 5, 6]] @ [1, 10, 100] == [321, 654].
        u0 = np.array([1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 1.0, 10.0, 100.0])
        _, _, y_np, _ = _call_continuous_with(model_np, u=u0)
        _, _, y_ca, _ = _call_continuous_with(model_ca, u=u0)

        np.testing.assert_allclose(y_np, np.array([321.0, 654.0]))
        np.testing.assert_allclose(self._as_numpy(y_ca), y_np, rtol=1e-10)


# =============================================================================
# Discrete function cross-backend tests
# =============================================================================


def _make_simple_ode():
    """dx/dt = -x + u system for integrator tests."""

    @fr.block
    def B():
        x = fr.state("x", 1)
        u = fr.input("u", 1)
        fr.dynamics({x: -x + u})
        fr.output("y", x)

    @fr.system
    def S():
        u = fr.input("u", 1)
        b = B(name="b")
        fr.connect(u, b.u)
        fr.export(y=b.y)

    return S()


class TestDiscreteFnCrossBackend:
    """discrete_fn consistency across NumPy / JAX / CasADi."""

    def test_numpy_euler_vs_jax_euler(self):
        pytest.importorskip("jax")
        builder = _make_simple_ode()
        plan = PyCompiler.compile_from_builder(builder)
        x0 = np.array([2.0])
        u0 = np.array([3.0])

        gen_np = NumPyGenerator()
        mod_np = gen_np.compile(plan, dt=0.01, integrator="euler")
        model_np = CompiledModel(mod_np, plan, backend=_NumpyMiniBackend.as_backend())
        xs_np = _rollout_xs(model_np, x0, u0, steps=3)

        gen_jax = JAXGenerator()
        mod_jax = gen_jax.compile(plan, dt=0.01, integrator="euler")
        model_jax = CompiledModel(mod_jax, plan, backend=_NumpyMiniBackend.as_backend())
        xs_jax = _rollout_xs(model_jax, x0, u0, steps=3)

        for i in range(3):
            np.testing.assert_allclose(
                xs_jax[i],
                xs_np[i],
                rtol=1e-6,
                err_msg=f"JAX vs NumPy mismatch at step {i}",
            )

    def test_numpy_rk4_vs_jax_rk4(self):
        pytest.importorskip("jax")
        builder = _make_simple_ode()
        plan = PyCompiler.compile_from_builder(builder)
        x0 = np.array([2.0])
        u0 = np.array([3.0])

        gen_np = NumPyGenerator()
        mod_np = gen_np.compile(plan, dt=0.01, integrator="rk4")
        model_np = CompiledModel(mod_np, plan, backend=_NumpyMiniBackend.as_backend())
        xs_np = _rollout_xs(model_np, x0, u0, steps=3)

        gen_jax = JAXGenerator()
        mod_jax = gen_jax.compile(plan, dt=0.01, integrator="rk4")
        model_jax = CompiledModel(mod_jax, plan, backend=_NumpyMiniBackend.as_backend())
        xs_jax = _rollout_xs(model_jax, x0, u0, steps=3)

        for i in range(3):
            np.testing.assert_allclose(
                xs_jax[i],
                xs_np[i],
                rtol=1e-5,
                err_msg=f"JAX vs NumPy RK4 mismatch at step {i}",
            )

    def test_numpy_euler_vs_casadi_euler(self):
        pytest.importorskip("casadi")
        builder = _make_simple_ode()
        plan = PyCompiler.compile_from_builder(builder)
        x0 = np.array([2.0])
        u0 = np.array([3.0])

        gen_np = NumPyGenerator()
        mod_np = gen_np.compile(plan, dt=0.01, integrator="euler")
        model_np = CompiledModel(mod_np, plan, backend=_NumpyMiniBackend.as_backend())
        xs_np = _rollout_xs(model_np, x0, u0, steps=3)

        gen_ca = CasADiGenerator()
        mod_ca = gen_ca.compile(plan, dt=0.01, integrator="euler")
        model_ca = CompiledModel(mod_ca, plan, backend=_NumpyMiniBackend.as_backend())
        xs_ca = _rollout_xs(model_ca, x0, u0, steps=3)

        for i in range(3):
            np.testing.assert_allclose(
                self._as_numpy(xs_ca[i]),
                xs_np[i],
                rtol=1e-10,
                err_msg=f"CasADi vs NumPy mismatch at step {i}",
            )

    @staticmethod
    def _as_numpy(val):
        """Convert CasADi/JAX value to numpy for comparison."""
        try:
            import casadi as ca

            if isinstance(val, (ca.SX, ca.MX, ca.DM)):
                return np.array(ca.DM(val)).flatten()
        except ImportError:
            pass
        return np.asarray(val).flatten()

    def test_casadi_source_uses_casadi_api(self):
        """CasADi generated source uses ca.norm_2 not ca.linalg.norm."""
        builder = _make_simple_ode()
        plan = PyCompiler.compile_from_builder(builder)
        gen = CasADiGenerator()
        src = gen._render_source(plan, integrator="euler")
        assert "linalg.norm" not in src, "CasADi should use norm_2, not linalg.norm"

    def test_jax_source_uses_single_step_discrete_fn(self):
        """JAX generated discrete_fn is single-step and does not scan."""
        builder = _make_simple_ode()
        plan = PyCompiler.compile_from_builder(builder)
        gen = JAXGenerator()
        src = gen._render_source(plan, integrator="euler")
        assert "lax.scan" not in src
        assert "def discrete_fn(" in src


# =============================================================================
# Cross-backend numerical equivalence: basic arithmetic
# =============================================================================


@_REQUIRES_ALL_BACKENDS
class TestCrossBackendArithmetic:
    """
    Verify basic arithmetic produces numerically identical results across backends.
    """

    @staticmethod
    def _as_numpy(val):
        """Convert CasADi/JAX value to numpy for comparison."""
        try:
            import casadi as ca

            if isinstance(val, (ca.SX, ca.MX, ca.DM)):
                return np.array(ca.DM(val)).flatten()
        except ImportError:
            pass
        return np.asarray(val).flatten()

    def _compile_and_run(self, backend_cls, builder, x0=None, u0=None):
        """Compile builder with given backend and run continuous_fn."""
        plan = PyCompiler.compile_from_builder(builder)
        gen = backend_cls()
        module = gen.compile(plan)
        model = CompiledModel(module, plan, backend=_NumpyMiniBackend.as_backend())
        n_x = model.module.n_x
        n_xd = model.module.n_xd
        n_u = model.module.n_u
        n_p = model.module.n_p
        return model.continuous_fn(
            0.0,
            np.zeros(n_x) if x0 is None else x0,
            np.zeros(n_xd),
            np.zeros(n_u) if u0 is None else u0,
            np.zeros(n_p),
        )

    def _compare_backend_outputs(
        self, builder, *backends, x0=None, u0=None, rtol=1e-10
    ):
        """Run builder through all given backends and compare outputs."""
        results = []
        for b_cls in backends:
            xdot, xd_next, y, effects = self._compile_and_run(
                b_cls, builder, x0=x0, u0=u0
            )
            results.append(
                {
                    "xdot": self._as_numpy(xdot),
                    "y": self._as_numpy(y),
                }
            )

        ref = results[0]
        for i, r in enumerate(results[1:], 1):
            np.testing.assert_allclose(
                r["xdot"], ref["xdot"], rtol=rtol, err_msg=f"Backend {i} xdot mismatch"
            )
            np.testing.assert_allclose(
                r["y"], ref["y"], rtol=rtol, err_msg=f"Backend {i} y mismatch"
            )
        return results

    # ------------------------------------------------------------------
    # Identity (passthrough)
    # ------------------------------------------------------------------

    def test_all_backends_identity(self):
        """y = u — all backends should agree."""

        @fr.system
        def S():
            u = fr.input("u", 1)
            fr.export(y=u)

        # JAX uses float32 by default, so use a looser tolerance
        self._compare_backend_outputs(
            S(),
            NumPyGenerator,
            JAXGenerator,
            CasADiGenerator,
            u0=np.array([3.14]),
            rtol=1e-5,
        )

    # ------------------------------------------------------------------
    # Arithmetic: add, sub, mul, div
    # ------------------------------------------------------------------

    def test_all_backends_addition(self):
        @fr.block
        def B():
            a = fr.input("a", 1)
            b = fr.input("b", 1)
            fr.output("y", a + b)

        @fr.system
        def S():
            a = fr.input("a", 1)
            b = fr.input("b", 1)
            blk = B(name="b")
            a >> blk.a
            b >> blk.b
            fr.export(y=blk.y)

        u0 = None
        # Build u for the model
        plan = PyCompiler.compile_from_builder(S())
        gen = NumPyGenerator()
        module = gen.compile(plan)
        model = CompiledModel(module, plan, backend=_NumpyMiniBackend.as_backend())
        u0 = model.u.build({"a": np.array([3.0]), "b": np.array([5.0])})

        # JAX default float32 might lose precision
        self._compare_backend_outputs(
            S(), NumPyGenerator, JAXGenerator, CasADiGenerator, u0=u0, rtol=1e-5
        )

    def test_all_backends_multiplication(self):
        @fr.block
        def B():
            a = fr.input("a", 1)
            b = fr.input("b", 1)
            fr.output("y", a * b)

        @fr.system
        def S():
            a = fr.input("a", 1)
            b = fr.input("b", 1)
            blk = B(name="b")
            a >> blk.a
            b >> blk.b
            fr.export(y=blk.y)

        plan = PyCompiler.compile_from_builder(S())
        gen = NumPyGenerator()
        module = gen.compile(plan)
        model = CompiledModel(module, plan, backend=_NumpyMiniBackend.as_backend())
        u0 = model.u.build({"a": np.array([3.0]), "b": np.array([5.0])})

        self._compare_backend_outputs(
            S(), NumPyGenerator, JAXGenerator, CasADiGenerator, u0=u0, rtol=1e-5
        )

    def test_all_backends_sine(self):
        """Sin function should agree across backends."""

        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.sin(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B(name="b")
            inp >> b.x
            fr.export(y=b.y)

        plan = PyCompiler.compile_from_builder(S())
        gen = NumPyGenerator()
        module = gen.compile(plan)
        model = CompiledModel(module, plan, backend=_NumpyMiniBackend.as_backend())
        u0 = model.u.build({"x": np.array([np.pi / 6])})

        self._compare_backend_outputs(
            S(), NumPyGenerator, JAXGenerator, CasADiGenerator, u0=u0, rtol=1e-6
        )

    def test_all_backends_exp(self):
        """Exp function should agree across backends."""

        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.exp(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B(name="b")
            inp >> b.x
            fr.export(y=b.y)

        plan = PyCompiler.compile_from_builder(S())
        gen = NumPyGenerator()
        module = gen.compile(plan)
        model = CompiledModel(module, plan, backend=_NumpyMiniBackend.as_backend())
        u0 = model.u.build({"x": np.array([1.0])})

        self._compare_backend_outputs(
            S(), NumPyGenerator, JAXGenerator, CasADiGenerator, u0=u0, rtol=1e-6
        )


# =============================================================================
# Cross-backend numerical equivalence: resource interpolation
# =============================================================================


@_REQUIRES_ALL_BACKENDS
class TestCrossBackendResources:
    """Verify resource interpolation produces consistent results across backends."""

    @staticmethod
    def _as_numpy(val):
        try:
            import casadi as ca

            if isinstance(val, (ca.SX, ca.MX, ca.DM)):
                return np.array(ca.DM(val)).flatten()
        except ImportError:
            pass
        return np.asarray(val).flatten()

    def test_interpolator_all_backends(self):
        """Interpolation result should agree across NumPy, JAX, CasADi."""

        @fr.block
        def Lookup():
            alpha = fr.input("alpha", (1,))
            cl = fr.resource.interpolator(
                name="cl",
                grid_points=[np.array([0.0, 1.0, 2.0])],
                values=np.array([10.0, 20.0, 30.0]),
            )
            fr.output("cl", cl(alpha))

        @fr.system
        def S():
            alpha = fr.input("alpha", (1,))
            lk = Lookup(name="lk")
            fr.connect(alpha, lk.alpha)
            fr.export(cl=lk.cl)

        resource_data = {
            "Root.lk::cl": {
                "grid_points": [np.array([0.0, 1.0, 2.0])],
                "values": np.array([10.0, 20.0, 30.0]),
                "method": "linear",
            },
        }

        builder = S()
        plan = PyCompiler.compile_from_builder(builder)

        # NumPy
        gen_np = NumPyGenerator()
        mod_np = gen_np.compile(plan, resource_map=resource_data)
        model_np = CompiledModel(mod_np, plan, backend=_NumpyMiniBackend.as_backend())
        u_np = model_np.u.build({"alpha": np.array([0.5])})
        _, _, y_np, _ = model_np.continuous_fn(
            0.0,
            np.zeros(model_np.module.n_x),
            np.zeros(model_np.module.n_xd),
            u_np,
            np.zeros(model_np.module.n_p),
        )

        # JAX
        gen_jax = JAXGenerator()
        mod_jax = gen_jax.compile(plan, resource_map=resource_data)
        model_jax = CompiledModel(mod_jax, plan, backend=fr.backends.jax)
        u_jax = model_jax.u.build({"alpha": np.array([0.5])})
        _, _, y_jax, _ = model_jax.continuous_fn(
            0.0,
            np.zeros(model_jax.module.n_x),
            np.zeros(model_jax.module.n_xd),
            u_jax,
            np.zeros(model_jax.module.n_p),
        )

        # CasADi
        gen_ca = CasADiGenerator()
        mod_ca = gen_ca.compile(plan, resource_map=resource_data)
        model_ca = CompiledModel(mod_ca, plan, backend=fr.backends.casadi)
        u_ca = model_ca.u.build({"alpha": np.array([0.5])})
        _, _, y_ca, _ = model_ca.continuous_fn(
            0.0,
            np.zeros(model_ca.module.n_x),
            np.zeros(model_ca.module.n_xd),
            u_ca,
            np.zeros(model_ca.module.n_p),
        )

        np_y = np.ravel(model_np.y.read(y_np)["cl"])[0]
        jax_y = np.ravel(model_jax.y.read(y_jax)["cl"])[0]
        ca_y = np.ravel(model_ca.y.read(y_ca)["cl"])[0]

        assert abs(np_y - 15.0) < 0.1, f"NumPy interp: expected ~15.0, got {np_y}"
        assert abs(jax_y - 15.0) < 0.1, f"JAX interp: expected ~15.0, got {jax_y}"
        assert abs(ca_y - 15.0) < 0.1, f"CasADi interp: expected ~15.0, got {ca_y}"

    def test_interpolator_at_grid_point_all_backends(self):
        """Interpolation at a grid point should be exact for all backends."""

        @fr.block
        def Lookup():
            alpha = fr.input("alpha", (1,))
            cl = fr.resource.interpolator(
                name="cl",
                grid_points=[np.array([0.0, 2.0, 4.0])],
                values=np.array([0.0, 100.0, 400.0]),
            )
            fr.output("cl", cl(alpha))

        @fr.system
        def S():
            alpha = fr.input("alpha", (1,))
            lk = Lookup(name="lk")
            fr.connect(alpha, lk.alpha)
            fr.export(cl=lk.cl)

        resource_data = {
            "Root.lk::cl": {
                "grid_points": [np.array([0.0, 2.0, 4.0])],
                "values": np.array([0.0, 100.0, 400.0]),
                "method": "linear",
            },
        }

        builder = S()
        plan = PyCompiler.compile_from_builder(builder)

        for backend_cls, name in [
            (NumPyGenerator, "NumPy"),
            (JAXGenerator, "JAX"),
            (CasADiGenerator, "CasADi"),
        ]:
            gen = backend_cls()
            mod = gen.compile(plan, resource_map=resource_data)
            runtime_backend = {
                NumPyGenerator: _NumpyMiniBackend.as_backend(),
                JAXGenerator: fr.backends.jax,
                CasADiGenerator: fr.backends.casadi,
            }[backend_cls]
            model = CompiledModel(mod, plan, backend=runtime_backend)
            u = model.u.build({"alpha": np.array([2.0])})
            _, _, y, _ = model.continuous_fn(
                0.0,
                np.zeros(model.module.n_x),
                np.zeros(model.module.n_xd),
                u,
                np.zeros(model.module.n_p),
            )
            val = np.ravel(model.y.read(y)["cl"])[0]
            assert abs(val - 100.0) < 1e-6, f"{name}: expected 100.0, got {val}"


# =============================================================================
# Cross-backend: more integrators (discrete_fn)
# =============================================================================


@_REQUIRES_ALL_BACKENDS
class TestCrossBackendMoreIntegrators:
    """Verify additional integrators produce consistent results across backends."""

    @staticmethod
    def _as_numpy(val):
        try:
            import casadi as ca

            if isinstance(val, (ca.SX, ca.MX, ca.DM)):
                return np.array(ca.DM(val)).flatten()
        except ImportError:
            pass
        return np.asarray(val).flatten()

    def test_all_backends_euler_simple_ode(self):
        """Euler integrator should agree across NumPy, JAX, CasADi."""
        builder = _make_simple_ode()
        plan = PyCompiler.compile_from_builder(builder)
        x0 = np.array([2.0])
        u0 = np.array([3.0])

        xs_list = []
        for backend_cls in (NumPyGenerator, JAXGenerator, CasADiGenerator):
            gen = backend_cls()
            mod = gen.compile(plan, dt=0.01, integrator="euler")
            model = CompiledModel(mod, plan, backend=_NumpyMiniBackend.as_backend())
            xs = _rollout_xs(model, x0, u0, steps=3)
            xs_list.append([self._as_numpy(x) for x in xs])

        ref = xs_list[0]
        for i, xs in enumerate(xs_list[1:], 1):
            for step in range(3):
                np.testing.assert_allclose(
                    xs[step],
                    ref[step],
                    rtol=1e-6,
                    err_msg=f"Backend {i} step {step} mismatch",
                )

    def test_all_backends_rk4_simple_ode(self):
        """RK4 integrator should agree across NumPy, JAX, CasADi."""
        builder = _make_simple_ode()
        plan = PyCompiler.compile_from_builder(builder)
        x0 = np.array([2.0])
        u0 = np.array([3.0])

        xs_list = []
        for backend_cls in (NumPyGenerator, JAXGenerator, CasADiGenerator):
            gen = backend_cls()
            mod = gen.compile(plan, dt=0.01, integrator="rk4")
            model = CompiledModel(mod, plan, backend=_NumpyMiniBackend.as_backend())
            xs = _rollout_xs(model, x0, u0, steps=3)
            xs_list.append([self._as_numpy(x) for x in xs])

        ref = xs_list[0]
        for i, xs in enumerate(xs_list[1:], 1):
            for step in range(3):
                np.testing.assert_allclose(
                    xs[step],
                    ref[step],
                    rtol=1e-6,
                    err_msg=f"Backend {i} step {step} mismatch",
                )

    # Note: SO3 manifold tests omitted — @fr.block(manifold=...) is not yet
    # supported in the current @fr.block API. When manifold support is added,
    # add cross-backend SO3 integration tests here.
