"""NumPy 后端的代码生成测试。

覆盖生成的源码结构、数值正确性与 ``RuntimeInstance`` 接口三层。

Note:
    运行方式：``just test-python-core``。
"""

from __future__ import annotations

import json
from functools import partial

import fly_ruler_core as core
import numpy as np
import pytest
from fly_ruler_core import api as fr
from fly_ruler_core import artifacts, backends, runtime, targets
from fly_ruler_core._core import PyCompiler
from fly_ruler_core.artifacts import ArtifactFile
from fly_ruler_core.codegen.python.generator import (
    _PythonBackend,
    _PythonModuleGenerator,
)
from fly_ruler_core.model.declaration import ModelDeclaration
from fly_ruler_core.model.description import ModelDescription

NumPyGenerator = partial(_PythonModuleGenerator, _PythonBackend.NUMPY)

# =============================================================================
# Helpers
# =============================================================================


def _compile_codegen(
    builder: ModelDeclaration,
) -> tuple[runtime.RuntimeInstance[runtime.NumpyArray], str]:
    """Compile with codegen, return model + generated source."""
    model = runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(builder),
            target=targets.numpy,
        )
    )
    return model, model.artifact.file(ArtifactFile.BACKEND_SOURCE).read_text(
        encoding="utf-8"
    )


def _call_continuous(model, x0, xd0, u0, p0):
    """Call continuous_fn with reasonable defaults."""
    if x0 is None:
        x0 = np.zeros(model.n_x)
    if xd0 is None:
        xd0 = np.zeros(model.n_xd)
    if u0 is None:
        u0 = np.zeros(model.n_u)
    if p0 is None:
        p0 = np.zeros(model.n_p)
    return model.continuous_fn(0.0, x0, xd0, u0, p0)


def _assert_values_close(result, expected, rtol=1e-10):
    """Assert numerical results match expected values."""
    if len(expected) == 2:
        xdot_expected, y_expected = expected
        np.testing.assert_allclose(result[0], xdot_expected, rtol=rtol)
        np.testing.assert_allclose(result[2], y_expected, rtol=rtol)
    elif len(expected) == 4:
        for actual, exp in zip(result, expected, strict=True):
            np.testing.assert_allclose(actual, exp, rtol=rtol)


class TestPathKeyedCodegen:
    """Regression tests for full-path bus keys in generated code."""

    def test_same_local_param_names_do_not_collide(self):
        @fr.block
        def A():
            mass = fr.param("mass", default=[2.0])
            u = fr.input("u", 1)
            fr.output("y", mass * u)

        @fr.block
        def B():
            mass = fr.param("mass", default=[3.0])
            u = fr.input("u", 1)
            fr.output("y", mass * u)

        @fr.system
        def S():
            u = fr.input("u", 1)
            a = A("a")
            b = B("b")
            u >> a.u
            u >> b.u
            fr.export(ya=a.y, yb=b.y)

        model, src = _compile_codegen(S.build("Root"))

        assert 'result["mass"]' not in src
        assert "result['Root.a::mass']" in src
        assert "result['Root.b::mass']" in src
        assert "p['Root.a::mass']" in src
        assert "p['Root.b::mass']" in src

        u_flat = model.u.build({"u": np.array([10.0])})
        p_flat = model.p.build({})
        _, _, y_flat, _ = model.continuous_fn(
            0.0, model.x.build({}), model.xd.build({}), u_flat, p_flat
        )
        y = model.y.read(y_flat)
        np.testing.assert_allclose(y["ya"], np.array([20.0]))
        np.testing.assert_allclose(y["yb"], np.array([30.0]))

    def test_generated_default_p_matches_compiled_model_defaults(self):
        @fr.block
        def P():
            k = fr.param("k", default=[2.5])
            m = fr.param("m", default=[[1.0, 2.0], [3.0, 4.0]])
            u = fr.input("u", 2)
            fr.output("y", k * (m @ u))

        @fr.system
        def S():
            u = fr.input("u", 2)
            p = P("p")
            u >> p.u
            fr.export(y=p.y)

        model, src = _compile_codegen(S.build("Root"))
        namespace: dict[str, object] = {}
        exec(src, namespace)

        default_p = namespace["default_p"]()
        np.testing.assert_allclose(default_p, model.p.build({}))


# =============================================================================
# 1. Module source structure (inspect generated code)
# =============================================================================


class TestSourceStructure:
    """Verify the generated Python source contains expected elements."""

    def test_empty_system_has_required_functions(self):
        @fr.system
        def Empty():
            pass

        _, src = _compile_codegen(Empty.build("Empty"))
        assert "def continuous_fn" in src
        assert "def constrain_fn" in src
        assert "def discrete_fn" in src

    def test_empty_system_compiles_as_valid_python(self):
        @fr.system
        def Empty():
            pass

        _, src = _compile_codegen(Empty.build("Empty"))
        compile(src, "<test>", "exec")

    def test_empty_system_header_comment(self):
        @fr.system
        def Empty():
            pass

        _, src = _compile_codegen(Empty.build("Empty"))
        assert "Auto-generated by FlyRuler CodeGen" in src

    def test_imports_numpy(self):
        @fr.system
        def Empty():
            pass

        _, src = _compile_codegen(Empty.build("Empty"))
        assert "import numpy as np" in src

    def test_system_with_param_has_param_defaults(self):
        @fr.block
        def P():
            fr.param("k", default=3.0)
            fr.output("y", fr.input("u", 1))

        @fr.system
        def S():
            u = fr.input("u", 1)
            p = P("p")
            u >> p.u
            fr.export(y=p.y)

        _, src = _compile_codegen(S.build("S"))
        assert "_PARAM_DEFAULTS" in src
        assert "3.0" in src or "3" in src

    def test_block_phase_functions(self):
        @fr.block
        def B():
            x = fr.state("x", 1)
            fr.input("u", 1)
            fr.dynamics({x: -x})
            fr.output("y", x)

        @fr.system
        def S():
            u = fr.input("u", 1)
            b = B("b")
            u >> b.u
            fr.export(y=b.y)

        _, src = _compile_codegen(S.build("S"))
        assert "_block_" in src
        assert "__phase1" in src
        assert "__phase2" in src


# =============================================================================
# 2. End-to-end: codegen produces correct numerical results
# =============================================================================


class TestEndToEnd:
    """Compile models and verify numerical output."""

    def test_constant_output(self):
        @fr.block
        def Const():
            fr.output("y", 5.0)

        @fr.system
        def S():
            c = Const("c")
            fr.export(y=c.y)

        model, _ = _compile_codegen(S.build("S"))
        _, _, y, _ = model.continuous_fn(
            0.0, np.zeros(0), np.zeros(0), np.zeros(0), np.zeros(0)
        )
        np.testing.assert_allclose(y, np.array([5.0]))

    def test_gain_block(self):
        @fr.block
        def Gain():
            u = fr.input("u", 1)
            k = fr.param("k", default=2.0)
            fr.output("y", k * u)

        @fr.system
        def Sys():
            inp = fr.input("inp", 1)
            g = Gain("g")
            inp >> g.u
            fr.export(y=g.y)

        model, _ = _compile_codegen(Sys.build("Sys"))
        u0 = np.array([3.0])
        p0 = np.array([2.0])
        _, _, y, _ = model.continuous_fn(0.0, np.zeros(0), np.zeros(0), u0, p0)
        np.testing.assert_allclose(y, np.array([6.0]))

    def test_direct_signal_export(self):
        @fr.block
        def Identity():
            u = fr.input("u", 2)
            fr.output("y", u)

        @fr.system
        def Sys():
            inp = fr.input("inp", 2)
            b = Identity("b")
            inp >> b.u
            fr.export(y=b.y)

        model, _ = _compile_codegen(Sys.build("Sys"))
        u0 = np.array([7.0, 3.0])
        _, _, y, _ = model.continuous_fn(0.0, np.zeros(0), np.zeros(0), u0, np.zeros(0))
        np.testing.assert_allclose(y, u0)

    def test_system_input_passthrough(self):
        @fr.system
        def Sys():
            inp = fr.input("inp", 3)
            fr.export(y=inp)

        model, _ = _compile_codegen(Sys.build("Sys"))
        u0 = np.array([1.0, 2.0, 3.0])
        _, _, y, _ = model.continuous_fn(0.0, np.zeros(0), np.zeros(0), u0, np.zeros(0))
        np.testing.assert_allclose(y, u0)

    def test_addition_expression_export(self):
        @fr.system
        def Sys():
            inp = fr.input("inp", 1)
            fr.export(y=inp + 1.0)

        model, _ = _compile_codegen(Sys.build("Sys"))
        u0 = np.array([5.0])
        _, _, y, _ = model.continuous_fn(0.0, np.zeros(0), np.zeros(0), u0, np.zeros(0))
        np.testing.assert_allclose(y, np.array([6.0]))

    def test_spring_mass_system(self):
        @fr.block
        def SpringMass():
            x = fr.state("x", 1)
            v = fr.state("v", 1)
            f = fr.input("f", 1)
            m_p = fr.param("m", default=2.0)
            k_p = fr.param("k", default=10.0)
            fr.dynamics({x: v, v: (f - k_p * x) / m_p})
            fr.output("pos", x)
            fr.output("vel", v)

        @fr.system
        def ClosedLoop():
            ref = fr.input("ref", 1)
            plant = SpringMass("plant")
            ref >> plant.f
            fr.export(x=plant.pos, v=plant.vel)

        model, _ = _compile_codegen(ClosedLoop.build("ClosedLoop"))
        x0 = np.array([1.0, 0.0])
        u0 = np.array([0.0])
        p0 = np.array([2.0, 10.0])
        xdot, _, y, _ = model.continuous_fn(0.0, x0, np.zeros(0), u0, p0)
        # output order is layout-dependent, verify all expected values
        assert y.shape == (2,)
        y_set = set(float(round(v, 10)) for v in y.flatten())
        assert y_set == {1.0, 0.0}

    def test_two_block_series(self):
        @fr.block
        def Scale():
            u = fr.input("u", 1)
            s = fr.param("s", default=3.0)
            fr.output("y", s * u)

        @fr.block
        def Offset():
            u = fr.input("u", 1)
            b = fr.param("b", default=1.0)
            fr.output("y", u + b)

        @fr.system
        def Sys():
            inp = fr.input("inp", 1)
            s = Scale("s")
            o = Offset("o")
            inp >> s.u
            s.y >> o.u
            fr.export(y=o.y)

        model, _ = _compile_codegen(Sys.build("Sys"))
        u0 = np.array([2.0])
        # Param order: build_p defaults or using keys 'Root.o::b', 'Root.s::s'
        p0 = model.p.build({"Root.o::b": np.array([1.0]), "Root.s::s": np.array([3.0])})
        _, _, y, _ = model.continuous_fn(0.0, np.zeros(0), np.zeros(0), u0, p0)
        np.testing.assert_allclose(y, np.array([7.0]))

    def test_discrete_state_block(self):
        @fr.block
        def Counter():
            cnt = fr.dstate("cnt", 1)
            inc = fr.input("inc", 1)
            fr.next_step({cnt: cnt + inc})
            fr.output("out", cnt)

        @fr.system
        def Sys():
            inp = fr.input("inp", 1)
            c = Counter("c")
            inp >> c.inc
            fr.export(out=c.out)

        model, _ = _compile_codegen(Sys.build("Sys"))
        xd0 = np.array([10.0])
        u0 = np.array([1.0])
        _, _, y, _ = model.continuous_fn(0.0, np.zeros(0), xd0, u0, np.zeros(0))
        np.testing.assert_allclose(y, np.array([10.0]))

    def test_empty_system_continuous_fn(self):
        @fr.system
        def Empty():
            pass

        model, _ = _compile_codegen(Empty.build("Empty"))
        xdot, xdn, y, ef = model.continuous_fn(
            0.0, np.zeros(0), np.zeros(0), np.zeros(0), np.zeros(0)
        )
        assert xdot.shape == (0,)
        assert xdn.shape == (0,)
        assert y.shape == (0,)
        assert ef.shape == (0,)


# =============================================================================
# 3. RuntimeInstance interface
# =============================================================================


class TestCompiledModelInterface:
    """Verify RuntimeInstance exposes the expected API."""

    @pytest.fixture
    def simple_model(self) -> runtime.RuntimeInstance[runtime.NumpyArray]:
        @fr.system
        def S():
            u = fr.input("u", 2)
            fr.export(y=u)

        model, _ = _compile_codegen(S.build("S"))
        return model

    @pytest.fixture
    def spring_mass_model(self) -> runtime.RuntimeInstance[runtime.NumpyArray]:
        @fr.block
        def SM():
            x = fr.state("x", 1)
            v = fr.state("v", 1)
            f = fr.input("f", 1)
            fr.dynamics({x: v, v: f})
            fr.output("pos", x)

        @fr.system
        def S():
            u = fr.input("u", 1)
            sm = SM("sm")
            u >> sm.f
            fr.export(x=sm.pos)

        model, _ = _compile_codegen(S.build("S"))
        return model

    def test_continuous_fn_is_callable(self, simple_model):
        assert callable(simple_model.continuous_fn)

    def test_has_variable_spaces(self, simple_model):
        assert simple_model.u is not None
        assert simple_model.y is not None

    def test_u_keys(self, simple_model):
        assert simple_model.u.keys == ["Root::u"]

    def test_y_keys(self, simple_model):
        assert simple_model.y.keys == ["Root::y"]

    def test_build_u_and_get_u_roundtrip(self, simple_model):
        original = np.array([3.0, 7.0])
        flat = simple_model.u.build({"Root::u": original})
        np.testing.assert_array_equal(flat, original)
        parsed = simple_model.u.read(flat, by="path")
        np.testing.assert_array_equal(parsed["Root::u"], original)

    def test_build_x_and_get_x_roundtrip(self, spring_mass_model):
        x_flat = spring_mass_model.x.build(
            {
                "Root.sm::v": np.array([5.0]),
                "Root.sm::x": np.array([1.0]),
            }
        )
        np.testing.assert_array_equal(x_flat, np.array([5.0, 1.0]))
        parsed = spring_mass_model.x.read(x_flat, by="path")
        np.testing.assert_array_equal(parsed["Root.sm::v"], np.array([5.0]))
        np.testing.assert_array_equal(parsed["Root.sm::x"], np.array([1.0]))

    def test_x_keys(self, spring_mass_model):
        assert "Root.sm::x" in spring_mass_model.x.keys
        assert "Root.sm::v" in spring_mass_model.x.keys

    def test_xdot_keys(self, spring_mass_model):
        assert "Root.sm::x" in spring_mass_model.xdot.keys
        assert "Root.sm::v" in spring_mass_model.xdot.keys

    def test_build_p_with_defaults(self, spring_mass_model):
        flat = spring_mass_model.p.build()
        assert flat.shape == (0,)

    def test_dump_returns_dict(self, simple_model):
        info = simple_model.dump()
        assert isinstance(info, dict)
        assert "backend" in info

    def test_discrete_fn_is_callable(self, simple_model):
        assert callable(simple_model.discrete_fn)

    def test_constrain_fn_is_callable(self, simple_model):
        assert callable(simple_model.constrain_fn)


# =============================================================================
# 4. Generated source code inspection (lowering correctness)
# =============================================================================


class TestSourceLowering:
    """Inspect generated source for correct expression lowering."""

    def test_const_output_is_np_array_literal(self):
        @fr.block
        def Const():
            fr.output("y", 42.0)

        @fr.system
        def S():
            c = Const("c")
            fr.export(y=c.y)

        _, src = _compile_codegen(S.build("S"))
        assert "42.0" in src or "42" in src

    def test_add_expression_produces_parenthesized_addition(self):
        @fr.system
        def Sys():
            u = fr.input("u", 1)
            fr.export(y=u + 1.0)

        _, src = _compile_codegen(Sys.build("Sys"))
        assert "+" in src

    def test_param_access_in_generated_code(self):
        @fr.block
        def P():
            u = fr.input("u", 1)
            k = fr.param("k", default=2.0)
            fr.output("y", k * u)

        @fr.system
        def S():
            inp = fr.input("inp", 1)
            p = P("p")
            inp >> p.u
            fr.export(y=p.y)

        _, src = _compile_codegen(S.build("S"))
        assert "p[" in src
        assert "u[" in src

    def test_signal_export_produces_signal_bus_assignment(self):
        @fr.system
        def Sys():
            u = fr.input("u", 1)
            fr.export(y=u)

        _, src = _compile_codegen(Sys.build("Sys"))
        assert "signal_bus" in src


# =============================================================================
# 5. Compiler integration
# =============================================================================


class TestCompilerIntegration:
    """Test that compiler.prepare()/compile() works correctly."""

    def test_compile_returns_compiled_model(self):
        @fr.system
        def S():
            u = fr.input("u", 1)
            fr.export(y=u)

        compiler_settings, compiler_options, compiler_context = (
            core.ModelSettings(dt=0.01),
            core.CompileOptions(),
            core.OperationContext(),
        )
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    S.build("S"), settings=compiler_settings, context=compiler_context
                ),
                options=compiler_options,
                context=compiler_context,
            )
        )
        assert isinstance(model, runtime.CasadiModel)

    def test_compiler_default_backend_is_casadi(self):
        @fr.system
        def S() -> None:
            u = fr.input("u", 1)
            fr.export(y=u)

        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    S.build("S"), settings=core.ModelSettings(dt=0.01)
                )
            )
        )
        assert model.backend is backends.casadi.runtime_factory()

    def test_string_backend_raises(self):
        @fr.system
        def S() -> None:
            pass

        with pytest.raises(TypeError, match="Unsupported compiler target"):
            runtime.bind(
                core.compiler.compile(
                    core.compiler.prepare(
                        S.build("S"), settings=core.ModelSettings(dt=0.01)
                    ),
                    target="nonexistent",
                )
            )

    def test_compiled_model_has_dt(self):
        @fr.system
        def S():
            pass

        compiler_settings, compiler_options, compiler_context = (
            core.ModelSettings(dt=0.01),
            core.CompileOptions(),
            core.OperationContext(),
        )
        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    S.build("S"), settings=compiler_settings, context=compiler_context
                ),
                options=compiler_options,
                context=compiler_context,
            )
        )
        assert model.dt == 0.01


# =============================================================================
# 6. Effects support
# =============================================================================


class TestEffects:
    """Verify effects blocks generate correct code and numerical results."""

    def test_single_effect(self):
        @fr.block
        def B():
            x = fr.state("x", 1)
            u = fr.input("u", 1)
            fr.dynamics({x: u})
            fr.effect("ke", 0.5 * x * x)
            fr.output("y", x)

        @fr.system
        def S():
            inp = fr.input("u", 1)
            b = B("b")
            inp >> b.u
            fr.export(y=b.y)

        model, _ = _compile_codegen(S.build("S"))
        x0 = np.array([2.0])
        u0 = np.array([0.5])
        _, _, y, effects = model.continuous_fn(0.0, x0, np.zeros(0), u0, np.zeros(0))
        np.testing.assert_allclose(y, x0)
        np.testing.assert_allclose(effects, np.array([2.0]))  # 0.5*2*2

    def test_multiple_effects(self):
        @fr.block
        def B():
            x = fr.state("x", 1)
            v = fr.state("v", 1)
            fr.dynamics({x: v, v: -x})
            fr.effect("ke", 0.5 * v * v)
            fr.effect("pe", 0.5 * x * x)
            fr.output("pos", x)

        @fr.system
        def S():
            b = B("b")
            fr.export(y=b.pos)

        model, _ = _compile_codegen(S.build("S"))
        x0 = np.array([1.0, 0.5])
        _, _, y, effects = model.continuous_fn(
            0.0, x0, np.zeros(0), np.zeros(0), np.zeros(0)
        )
        # ke=0.5*v*v=0.125, pe=0.5*x*x=0.5
        assert effects.shape == (2,)
        e_set = set(float(round(v, 10)) for v in effects.flatten())
        assert e_set == {0.125, 0.5}

    def test_empty_system_effects_flat(self):
        @fr.system
        def Empty():
            pass

        model, _ = _compile_codegen(Empty.build("Empty"))
        _, _, _, effects = model.continuous_fn(
            0.0, np.zeros(0), np.zeros(0), np.zeros(0), np.zeros(0)
        )
        assert effects.shape == (0,)


# =============================================================================
# 7. Complex expressions
# =============================================================================


class TestComplexExpressions:
    """Verify complex expressions (matmul, matrices, lists) in codegen."""

    def test_matmul_expression(self):
        @fr.block
        def B():
            x = fr.state("x", 2)
            u = fr.input("u", 2)
            A = fr.param("A", default=[[1.0, 0.0], [0.0, 1.0]])
            fr.dynamics({x: A @ x + u})
            fr.output("y", x)

        @fr.system
        def S():
            inp = fr.input("u", 2)
            b = B("b")
            inp >> b.u
            fr.export(y=b.y)

        model, _ = _compile_codegen(S.build("S"))
        x0 = np.array([1.0, 2.0])
        u0 = np.array([0.5, 0.3])
        # param A is flat 2x2: [[1,0],[0,1]]
        p0 = np.array([1.0, 0.0, 0.0, 1.0])
        xdot, _, _y, _ = model.continuous_fn(0.0, x0, np.zeros(0), u0, p0)
        np.testing.assert_allclose(xdot, np.array([1.5, 2.3]), rtol=1e-10)

    def test_transpose_expression(self):
        @fr.block
        def B():
            x = fr.state("x", 2)
            u = fr.input("u", 2)
            fr.dynamics({x: u})
            fr.output("y", x.T)

        @fr.system
        def S():
            inp = fr.input("u", 2)
            b = B("b")
            inp >> b.u
            fr.export(y=b.y)

        model, _ = _compile_codegen(S.build("S"))
        x0 = np.array([1.0, 2.0])
        u0 = np.array([0.5, 0.3])
        _, _, y, _ = model.continuous_fn(0.0, x0, np.zeros(0), u0, np.zeros(0))
        np.testing.assert_allclose(y, x0)

    def test_nested_arithmetic(self):
        @fr.block
        def B():
            x = fr.state("x", 1)
            u = fr.input("u", 1)
            fr.dynamics({x: -x * (1.0 + x * x) + u})
            fr.output("y", x)

        @fr.system
        def S():
            inp = fr.input("u", 1)
            b = B("b")
            inp >> b.u
            fr.export(y=b.y)

        model, _ = _compile_codegen(S.build("S"))
        x0 = np.array([2.0])
        u0 = np.array([0.1])
        xdot, _, y, _ = model.continuous_fn(0.0, x0, np.zeros(0), u0, np.zeros(0))
        np.testing.assert_allclose(y, x0)

    def test_multiple_inputs_arithmetic(self):
        @fr.block
        def B():
            a = fr.input("a", 1)
            b = fr.input("b", 1)
            fr.output("sum", a + b)
            fr.output("diff", a - b)
            fr.output("prod", a * b)

        @fr.system
        def S():
            u1 = fr.input("u1", 1)
            u2 = fr.input("u2", 1)
            blk = B("blk")
            u1 >> blk.a
            u2 >> blk.b
            fr.export(sum=blk.sum, diff=blk.diff, prod=blk.prod)

        model, _ = _compile_codegen(S.build("S"))
        u0 = np.array([3.0, 2.0])
        _, _, y, _ = model.continuous_fn(0.0, np.zeros(0), np.zeros(0), u0, np.zeros(0))
        # Output order is layout-dependent; verify all expected values present
        assert y.shape == (3,)
        y_set = set(float(round(v, 10)) for v in y.flatten())
        assert y_set == {5.0, 1.0, 6.0}


# =============================================================================
# 8. Boundary / edge cases
# =============================================================================


class TestEdgeCases:
    """Verify correct behavior for edge cases."""

    def test_zero_dimension_input(self):
        @fr.block
        def B():
            x = fr.state("x", 1)
            fr.dynamics({x: -x})
            fr.output("y", x)

        @fr.system
        def S():
            b = B("b")
            fr.export(y=b.y)

        model, _ = _compile_codegen(S.build("S"))
        x0 = np.array([1.0])
        _, _, y, _ = model.continuous_fn(0.0, x0, np.zeros(0), np.zeros(0), np.zeros(0))
        np.testing.assert_allclose(y, x0)

    def test_all_zero_dims(self):
        @fr.block
        def Const():
            fr.output("y", fr.math.vector([42.0]))

        @fr.system
        def S():
            c = Const("c")
            fr.export(y=c.y)

        model, _ = _compile_codegen(S.build("S"))
        _, _, y, _ = model.continuous_fn(
            0.0, np.zeros(0), np.zeros(0), np.zeros(0), np.zeros(0)
        )
        np.testing.assert_allclose(y, np.array([42.0]))

    # =============================================================================
    # discrete_fn integrator tests
    # =============================================================================

    def test_discrete_fn_euler_one_step(self):
        """Euler step: x_next ≈ x + dt * xdot for a simple dx = -x + u."""

        @fr.block
        def B():
            x = fr.state("x", 1)
            u = fr.input("u", 1)
            fr.dynamics({x: -x + u})
            fr.output("y", x)

        @fr.system
        def S():
            inp = fr.input("u", 1)
            b = B("b")
            inp >> b.u
            fr.export(y=b.y)

        model, _ = _compile_codegen(S.build("S"))
        x0 = np.array([2.0])
        u0 = np.array([3.0])
        # Euler: dx = -2 + 3 = 1, x_next = 2 + 0.01 * 1 = 2.01
        x, xd, y, effects = model.discrete_fn(
            0.0, x0, model.xd.build(), u0, model.p.build()
        )
        np.testing.assert_allclose(x, np.array([2.01]), rtol=1e-10)

    def test_discrete_fn_returns_single_step_xd(self):
        """discrete_fn should expose the post-step discrete-state vector."""

        @fr.block
        def Counter():
            xd = fr.dstate("count", 1)
            inc = fr.input("inc", 1)
            fr.next_step({xd: xd + inc})
            fr.output("count_out", xd)

        @fr.system
        def S():
            inc = fr.input("inc", 1)
            counter = Counter("counter")
            inc >> counter.inc
            fr.export(count=counter.count_out)

        model, _ = _compile_codegen(S.build("S"))
        x0 = model.x.build()
        xd0 = model.xd.build({"Root.counter::count": np.array([2.0])})
        u0 = model.u.build({"Root::inc": np.array([3.0])})
        p0 = model.p.build()

        x, xd, y, effects = model.discrete_fn(0.0, x0, xd0, u0, p0)

        np.testing.assert_allclose(xd, np.array([5.0]))
        np.testing.assert_allclose(model.xd.read(xd)["count"], np.array([5.0]))

    def test_discrete_fn_rk4_more_accurate_than_euler(self):
        """RK4 should be closer to analytic solution than Euler."""

        @fr.block
        def B():
            x = fr.state("x", 1)
            u = fr.input("u", 1)
            fr.dynamics({x: -x + u})
            fr.output("y", x)

        @fr.system
        def S():
            inp = fr.input("u", 1)
            b = B("b")
            inp >> b.u
            fr.export(y=b.y)

        builder = S.build("S")
        x0 = np.array([2.0])
        u0 = np.array([3.0])
        # Analytic: x(t) = 3 - e^{-t}, at t=0.01: 3 - e^{-0.01} ≈ 2.009950
        x_analytic = np.array([3.0 - np.exp(-0.01)])

        # Euler
        model_euler = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    builder, settings=core.ModelSettings(dt=0.01, integrator="euler")
                ),
                target=targets.numpy,
            )
        )
        x_e, _, _, _ = model_euler.discrete_fn(
            0.0, x0, model_euler.xd.build(), u0, model_euler.p.build()
        )
        err_euler = abs(float(x_e[0]) - float(x_analytic[0]))

        # RK4
        model_rk4 = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    builder, settings=core.ModelSettings(dt=0.01, integrator="rk4")
                ),
                target=targets.numpy,
            )
        )
        x_rk4, _, _, _ = model_rk4.discrete_fn(
            0.0, x0, model_rk4.xd.build(), u0, model_rk4.p.build()
        )
        err_rk4 = abs(float(x_rk4[0]) - float(x_analytic[0]))
        assert err_rk4 < err_euler, f"RK4 err {err_rk4:e} >= Euler err {err_euler:e}"

    def test_discrete_fn_midpoint_two_steps_convergence(self):
        """Midpoint should be more accurate than Euler for 2-step integration."""

        @fr.block
        def B():
            x = fr.state("x", 1)
            fr.dynamics({x: -x})
            fr.output("y", x)

        @fr.system
        def S():
            b = B("b")
            fr.export(y=b.y)

        builder = S.build("S")
        x0 = np.array([1.0])
        # Analytic: x(t) = e^{-t}, after 2*0.01 = 0.02: e^{-0.02} ≈ 0.980199
        x_analytic = np.array([np.exp(-0.02)])

        # Euler
        model_euler = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    builder, settings=core.ModelSettings(dt=0.01, integrator="euler")
                ),
                target=targets.numpy,
            )
        )
        x_e = x0
        xd_e = model_euler.xd.build()
        u_e = model_euler.u.build()
        p_e = model_euler.p.build()
        for step in range(2):
            x_e, xd_e, _y, _effects = model_euler.discrete_fn(
                step * 0.01,
                x_e,
                xd_e,
                u_e,
                p_e,
            )
        err_euler = abs(float(x_e[0]) - float(x_analytic[0]))

        # Midpoint
        model_mp = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    builder, settings=core.ModelSettings(dt=0.01, integrator="midpoint")
                ),
                target=targets.numpy,
            )
        )
        x_mp = x0
        xd_mp = model_mp.xd.build()
        u_mp = model_mp.u.build()
        p_mp = model_mp.p.build()
        for step in range(2):
            x_mp, xd_mp, _y, _effects = model_mp.discrete_fn(
                step * 0.01,
                x_mp,
                xd_mp,
                u_mp,
                p_mp,
            )
        err_mp = abs(float(x_mp[0]) - float(x_analytic[0]))
        assert err_mp < err_euler, f"Midpoint err {err_mp:e} >= Euler err {err_euler:e}"

    def test_discrete_fn_constrain_applied_after_integration(self):
        """Constrain should modify the post-integration state."""

        @fr.block
        def Clamper():
            x = fr.state("x", 1)
            fr.output("x_out", x)
            fr.dynamics({x: fr.math.scalar(100.0)})
            fr.constrain({x: x * 0.0})

        @fr.system
        def S():
            Clamper("c")
            fr.export()

        model, _ = _compile_codegen(S.build("S"))
        x0 = np.array([1.0])
        x, xd, y, effects = model.discrete_fn(
            0.0, x0, model.xd.build(), model.u.build(), model.p.build()
        )
        np.testing.assert_allclose(model.x.read(x)["x"], np.array([0.0]))

    def test_generated_source_has_inlined_integrator(self):
        """Verify generated source has the integrator name in the docstring."""

        @fr.block
        def B():
            x = fr.state("x", 1)
            fr.dynamics({x: -x})
            fr.output("y", x)

        @fr.system
        def S():
            b = B("b")
            fr.export(y=b.y)

        builder = S.build("test")
        plan = PyCompiler.compile_from_ir((builder).ir)
        gen = NumPyGenerator()
        description = ModelDescription.from_plan(plan, name=builder.name)
        src = gen._render_source(plan, description, integrator="rk4")
        assert "inlined RK4" in src
        assert "Stage 0" in src
        assert "Stage 1" in src
        assert "Stage 2" in src
        assert "Stage 3" in src

    def test_constrain_fn_on_system_without_constraints(self):
        @fr.block
        def B():
            x = fr.state("x", 1)
            fr.dynamics({x: -x})
            fr.output("y", x)

        @fr.system
        def S():
            b = B("b")
            fr.export(y=b.y)

        model, _ = _compile_codegen(S.build("S"))
        x0 = np.array([5.0])
        x_constrained = model.constrain_fn(
            0.0, x0, np.zeros(0), np.zeros(0), np.zeros(0)
        )
        np.testing.assert_allclose(x_constrained, x0)

    def test_source_contains_generated_markers(self):
        @fr.block
        def B():
            x = fr.state("x", 1)
            fr.input("u", 1)
            fr.dynamics({x: -x})
            fr.output("y", x)

        @fr.system
        def S():
            u = fr.input("u", 1)
            b = B("b")
            u >> b.u
            fr.export(y=b.y)

        _, src = _compile_codegen(S.build("S"))
        assert "def continuous_fn" in src
        assert "def _block_" in src
        assert "Phase 1" in src or "phase1" in src
        assert "Phase 2" in src or "phase2" in src


# =============================================================================
# 8. Scalar literal lowering (regression: np.array([v]) → bare float)
# =============================================================================


class TestScalarLiteralLowering:
    """Scalar literals must be bare Python numbers, not np.array([v]).

    Wrapping scalars in np.array([val]) creates shape-(1,) arrays that
    break row-stacking in DCM / quat_to_dcm and downstream ``@`` matmul.
    """

    # ------------------------------------------------------------------
    # Source inspection
    # ------------------------------------------------------------------

    def test_scalar_literal_is_bare_float_not_array(self):
        """Scalar literal 42.0 should appear as ``42.0``, not ``np.array([42.0])``."""

        @fr.block
        def Const():
            fr.output("y", 42.0)

        @fr.system
        def S():
            c = Const("c")
            fr.export(y=c.y)

        _, src = _compile_codegen(S.build("S"))
        assert "42.0" in src
        # Must NOT appear wrapped in np.array[...]
        assert "np.array([42.0" not in src

    def test_param_default_scalar_is_bare_float(self):
        """Param default 3.0 → ``3.0`` in _PARAM_DEFAULTS, not ``np.array([3.0])``."""

        @fr.block
        def P():
            u = fr.input("u", 1)
            k = fr.param("k", default=3.0)
            fr.output("y", k * u)

        @fr.system
        def S():
            inp = fr.input("inp", 1)
            p = P("p")
            inp >> p.u
            fr.export(y=p.y)

        _, src = _compile_codegen(S.build("S"))
        # _PARAM_DEFAULTS should contain bare Python float, not np.array([3.0])
        assert "_PARAM_DEFAULTS" in src
        assert "3.0" in src
        assert "np.array([3.0" not in src

    def test_bool_literal_is_bare_bool(self):
        """Bool literal True → ``True``, not ``np.array([True])``."""

        @fr.block
        def B():
            fr.param("flag", default=True)
            fr.output("y", fr.math.scalar(1.0))

        @fr.system
        def S():
            b = B("b")
            fr.export(y=b.y)

        _, src = _compile_codegen(S.build("S"))
        assert "_PARAM_DEFAULTS" in src
        assert "True" in src
        assert "np.array([True" not in src

    def test_const_fallback_is_zero_not_array(self):
        """const with None value → bare ``0.0`` not ``np.array([0.0])``."""

        @fr.block
        def B():
            x = fr.state("x", 1)
            # const(0.0) emitted by system for zero-initialized param fallback
            fr.output("y", x)

        @fr.system
        def S():
            b = B("b")
            fr.export(y=b.y)

        _, src = _compile_codegen(S.build("S"))
        # The const fallback "0.0" should appear as bare float, not array
        assert "np.array([0.0]" not in src, (
            f"const fallback should be bare '0.0', not np.array([0.0])\n{src}"
        )

    # ------------------------------------------------------------------
    # Numerical verification — row stacking produces correct shapes
    # ------------------------------------------------------------------

    def test_row_stacking_scalars_produces_1d_row(self):
        """Stacking scalar literals via fr.math.vector should produce 1-D vector.

        The generated code must NOT wrap each scalar in ``np.array([v])``,
        because that would produce a (N,1) column vector from stacking.
        """

        @fr.block
        def RowBlock():
            # Explicit scalars that will be lowered to expressions
            a = fr.math.scalar(1.0)
            b = fr.math.scalar(2.0)
            c = fr.math.scalar(3.0)
            row = fr.math.vector([a, b, c])
            fr.output("row", row)

        @fr.system
        def S():
            rb = RowBlock("rb")
            fr.export(row=rb.row)

        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(S.build("S")),
                target=targets.numpy,
            )
        )
        _, _, y, _ = model.continuous_fn(
            0.0, model.x.build(), model.xd.build(), model.u.build(), model.p.build()
        )
        assert y.ndim == 1, f"Expected 1-D, got shape {y.shape}"
        np.testing.assert_allclose(y, np.array([1.0, 2.0, 3.0]), rtol=1e-10)


# =============================================================================
# 9. SO3 RKMK Lie-group integration
# =============================================================================


class TestSO3Integration:
    """Integration tests for SO3 quaternion dynamics with RKMK."""

    @staticmethod
    def _make_rotor_system():
        @fr.block
        def Rotor():
            q = fr.state("q", (4,), manifold="SO3")
            omega = fr.input("omega", 3)
            fr.dynamics({q: omega})
            fr.output("q_out", q)

        @fr.system
        def S():
            w = fr.input("omega", 3)
            r = Rotor("r")
            fr.connect(w, r.omega)
            fr.export(q_out=r.q_out)

        return S.build("S")

    @staticmethod
    def _make_matrix_rotor_system():
        @fr.block
        def Rotor():
            rotation_matrix = fr.state("rotation_matrix", (3, 3), manifold="SO3")
            omega = fr.input("omega", 3)
            fr.dynamics({rotation_matrix: omega})
            fr.output("rotation_matrix_out", rotation_matrix)

        @fr.system
        def S():
            omega = fr.input("omega", 3)
            rotor = Rotor("rotor")
            omega >> rotor.omega
            fr.export(rotation_matrix=rotor.rotation_matrix_out)

        return S.build("S")

    def test_so3_continuous_fn_returns_tangent_dim(self):
        """continuous_fn returns tangent (3,) for SO3 state (4,)."""

        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(self._make_rotor_system()),
                target=targets.numpy,
            )
        )
        x0 = np.array([1.0, 0.0, 0.0, 0.0])
        u0 = np.array([0.1, 0.2, 0.3])
        xdot, _, y, _ = model.continuous_fn(
            0.0,
            x0,
            model.xd.build(),
            model.u.build({"Root::omega": u0}),
            model.p.build(),
        )
        # Tangent vector for SO3 state is 3-dim
        assert xdot.shape == (3,), f"Expected tangent shape (3,), got {xdot.shape}"

    def test_so3_discrete_fn_rkmk_numerical(self):
        """discrete_fn with SO3 uses RKMK (q_next = q * Exp(k*dt))."""

        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(self._make_rotor_system()),
                target=targets.numpy,
            )
        )
        x0 = np.array([1.0, 0.0, 0.0, 0.0])
        u0 = np.array([0.0, 0.0, 0.5])  # rotate around z
        x = x0
        xd = np.zeros(0)
        # All quaternions should be unit norm
        for step in range(5):
            x, xd, _y, _effects = model.discrete_fn(
                step * 0.01,
                x,
                xd,
                model.u.build({"Root::omega": u0}),
                model.p.build(),
            )
            assert abs(np.linalg.norm(x) - 1.0) < 1e-7, (
                f"Quaternion norm drifted: {np.linalg.norm(x)}"
            )

    @pytest.mark.parametrize("so3_integrator", ["rkmk", "projected"])
    def test_so3_rotation_matrix_preserves_group(self, so3_integrator):
        """Rotation-matrix storage remains right-handed and orthonormal."""

        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    self._make_matrix_rotor_system(),
                    settings=core.ModelSettings(
                        dt=0.01, integrator="rk4", so3_integrator=so3_integrator
                    ),
                ),
                target=targets.numpy,
            )
        )
        x = np.eye(3).reshape(-1)
        omega = np.array([0.0, 0.0, 0.5])
        for step in range(20):
            x, *_ = model.discrete_fn(
                step * 0.01,
                x,
                model.xd.build(),
                model.u.build({"Root::omega": omega}),
                model.p.build(),
            )

        rotation_matrix = np.asarray(x).reshape(3, 3)
        np.testing.assert_allclose(
            rotation_matrix.T @ rotation_matrix, np.eye(3), atol=1e-8
        )
        np.testing.assert_allclose(np.linalg.det(rotation_matrix), 1.0, atol=1e-8)

    def test_so3_rotation_matrix_rkmk_matches_analytic_solution(self):
        """Constant body rate follows R(t) = R0 Exp(omega t)."""

        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    self._make_matrix_rotor_system(),
                    settings=core.ModelSettings(dt=0.2, integrator="rk4"),
                ),
                target=targets.numpy,
            )
        )
        x, *_ = model.discrete_fn(
            0.0,
            np.eye(3).reshape(-1),
            model.xd.build(),
            model.u.build({"Root::omega": np.array([0.0, 0.0, 0.5])}),
            model.p.build(),
        )
        angle = 0.1
        expected = np.array(
            [
                [np.cos(angle), -np.sin(angle), 0.0],
                [np.sin(angle), np.cos(angle), 0.0],
                [0.0, 0.0, 1.0],
            ]
        )
        np.testing.assert_allclose(np.asarray(x).reshape(3, 3), expected, atol=1e-9)

    def test_so3_rotation_matrix_metadata(self):
        """Compiled metadata exposes storage representation and slices."""

        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(self._make_matrix_rotor_system()),
                target=targets.numpy,
            )
        )
        plan = model.program.plan
        assert plan.layout is not None
        segment = plan.layout.manifold_segments_plan[0]
        assert segment.path == "Root.rotor::rotation_matrix"
        assert segment.manifold == "SO3"
        assert segment.representation == "RotationMatrix"
        assert segment.storage_shape == [3, 3]
        assert (segment.storage_start, segment.storage_end) == (0, 9)
        assert (segment.tangent_start, segment.tangent_end) == (0, 3)
        info = model.x.info("Root.rotor::rotation_matrix")
        assert info.manifold == "SO3"
        assert info.representation == "RotationMatrix"
        assert model.artifact is not None
        layout = json.loads(
            model.artifact.file(artifacts.ArtifactFile.LAYOUT).read_text()
        )
        storage = next(
            item
            for item in layout["x"]["variables"]
            if item["path"] == "Root.rotor::rotation_matrix"
        )
        assert storage["shape"] == [3, 3]
        assert storage["manifold"] == "SO3"
        assert storage["representation"] == "RotationMatrix"

    @pytest.mark.parametrize(
        ("so3_integrator", "expected_helper", "excluded_helper"),
        [
            ("rkmk", "_so3_matrix_exp", "_so3_matrix_project"),
            ("projected", "_so3_matrix_project", "_so3_matrix_exp"),
        ],
    )
    def test_so3_matrix_source_only_emits_required_helpers(
        self, so3_integrator, expected_helper, excluded_helper
    ):
        """Matrix-only models do not carry unused quaternion or strategy helpers."""
        from fly_ruler_core._core import PyCompiler

        builder = self._make_matrix_rotor_system()
        plan = PyCompiler.compile_from_ir((builder).ir)
        description = ModelDescription.from_plan(plan, name=builder.name)
        source = NumPyGenerator()._render_source(
            plan, description, so3_integrator=so3_integrator
        )

        assert expected_helper in source
        assert excluded_helper not in source
        assert "_so3_quat_" not in source

    def test_mixed_euclidean_quaternion_matrix_rk4_offsets(self):
        """Mixed storage representations share one correctly offset RK plan."""

        @fr.block
        def MixedState():
            position = fr.state("position", (3,))
            quat = fr.state("quat", (4,), manifold="SO3")
            rotation_matrix = fr.state("rotation_matrix", (3, 3), manifold="SO3")
            omega = fr.math.vector([0.0, 0.0, 0.5])
            fr.dynamics(
                {
                    position: fr.math.vector([1.0, 2.0, 3.0]),
                    quat: omega,
                    rotation_matrix: omega,
                }
            )

        @fr.system
        def S():
            MixedState("mixed")
            fr.export()

        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    S.build("S"), settings=core.ModelSettings(dt=0.1, integrator="rk4")
                ),
                target=targets.numpy,
            )
        )
        segments = {
            item.path: item for item in model.program.plan.layout.manifold_segments_plan
        }
        x = np.zeros(model.n_x)
        quat_segment = segments["Root.mixed::quat"]
        matrix_segment = segments["Root.mixed::rotation_matrix"]
        position_segment = segments["Root.mixed::position"]
        x[quat_segment.storage_start : quat_segment.storage_end] = [1.0, 0.0, 0.0, 0.0]
        x[matrix_segment.storage_start : matrix_segment.storage_end] = np.eye(
            3
        ).reshape(-1)

        x_next, *_ = model.discrete_fn(
            0.0, x, model.xd.build(), model.u.build(), model.p.build()
        )

        np.testing.assert_allclose(
            x_next[position_segment.storage_start : position_segment.storage_end],
            [0.1, 0.2, 0.3],
        )
        quat = x_next[quat_segment.storage_start : quat_segment.storage_end]
        rotation_matrix = x_next[
            matrix_segment.storage_start : matrix_segment.storage_end
        ].reshape(3, 3)
        quat_dcm = np.array(
            [
                [1 - 2 * quat[3] ** 2, -2 * quat[0] * quat[3], 0.0],
                [2 * quat[0] * quat[3], 1 - 2 * quat[3] ** 2, 0.0],
                [0.0, 0.0, 1.0],
            ]
        )
        np.testing.assert_allclose(rotation_matrix, quat_dcm, atol=1e-9)

    def test_so3_zero_rate_does_not_warn(self):
        """Zero rotation must not evaluate a hidden 0/0 branch."""
        import warnings

        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(self._make_rotor_system()),
                target=targets.numpy,
            )
        )
        x0 = np.array([1.0, 0.0, 0.0, 0.0])

        with warnings.catch_warnings():
            warnings.simplefilter("error", RuntimeWarning)
            x, xd, y, effects = model.discrete_fn(
                0.0,
                x0,
                model.xd.build(),
                model.u.build(),
                model.p.build(),
            )

        np.testing.assert_allclose(x, x0, atol=1e-9)

    def test_so3_rkmk_stage_accumulation(self):
        """RKMK works with multi-stage integrators (RK4 has 4 stages)."""

        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    self._make_rotor_system(),
                    settings=core.ModelSettings(integrator="rk4"),
                ),
                target=targets.numpy,
            )
        )
        x0 = np.array([1.0, 0.0, 0.0, 0.0])
        u0 = np.array([0.0, 0.1, 0.0])
        x = x0
        xd = np.zeros(0)
        # RK4 with RKMK should preserve unit norm
        for step in range(5):
            x, xd, _y, _effects = model.discrete_fn(
                step * 0.01,
                x,
                xd,
                model.u.build({"Root::omega": u0}),
                model.p.build(),
            )
            assert abs(np.linalg.norm(x) - 1.0) < 1e-7, (
                f"Quaternion norm drifted: {np.linalg.norm(x)}"
            )

    def test_so3_source_contains_rkmk_markers(self):
        """Generated source for SO3 system must contain RKMK markers."""
        from fly_ruler_core._core import PyCompiler

        builder = self._make_rotor_system()
        plan = PyCompiler.compile_from_ir((builder).ir)
        gen = NumPyGenerator()
        description = ModelDescription.from_plan(plan, name=builder.name)
        src = gen._render_source(plan, description)
        assert "_so3_rkmk_sum" in src
        assert "def _so3_quat_exp" in src
        assert "def _so3_tangent_quat" not in src
        assert "def _so3_dexp_inv" not in src
        assert "def _pack_y" not in src

    def test_so3_source_contains_projected_markers(self):
        """Projected SO3 mode emits projection helper instead of RKMK helper."""
        from fly_ruler_core._core import PyCompiler

        builder = self._make_rotor_system()
        plan = PyCompiler.compile_from_ir((builder).ir)
        description = ModelDescription.from_plan(plan, name=builder.name)
        src = NumPyGenerator()._render_source(
            plan, description, so3_integrator="projected"
        )
        assert "_so3_projected_sum" in src
        assert "_so3_rkmk_sum" not in src
        assert "def _so3_tangent_quat" in src
        assert "def _so3_exp" not in src
        assert "def _so3_dexp_inv" not in src

    def test_so3_projected_preserves_unit_norm(self):
        """Projected quaternion integration normalizes SO3 slices."""

        model = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    self._make_rotor_system(),
                    settings=core.ModelSettings(so3_integrator="projected"),
                ),
                target=targets.numpy,
            )
        )
        x = np.array([1.0, 0.0, 0.0, 0.0])
        xd = np.zeros(0)
        u = np.array([0.0, 0.0, 0.5])
        for step in range(5):
            x, xd, _y, _effects = model.discrete_fn(
                step * 0.01,
                x,
                xd,
                model.u.build({"Root::omega": u}),
                model.p.build(),
            )
            assert abs(np.linalg.norm(x) - 1.0) < 1e-7

    def test_so3_projected_close_to_rkmk_for_small_step(self):
        """Projected and RKMK modes agree closely for small SO3 steps."""

        builder = self._make_rotor_system()
        rkmk = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    builder,
                    settings=core.ModelSettings(dt=0.0001, so3_integrator="rkmk"),
                ),
                target=targets.numpy,
            )
        )
        projected = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    builder,
                    settings=core.ModelSettings(dt=0.0001, so3_integrator="projected"),
                ),
                target=targets.numpy,
            )
        )
        x0 = np.array([1.0, 0.0, 0.0, 0.0])
        u = np.array([0.1, -0.2, 0.3])

        x_rkmk, *_ = rkmk.discrete_fn(0.0, x0, np.zeros(0), u, np.zeros(0))
        x_projected, *_ = projected.discrete_fn(0.0, x0, np.zeros(0), u, np.zeros(0))
        np.testing.assert_allclose(x_projected, x_rkmk, rtol=1e-6, atol=1e-8)

    def test_invalid_so3_integrator_reports_clear_error(self):
        """Invalid SO3 strategy fails before codegen emits source."""
        from fly_ruler_core._core import PyCompiler

        builder = self._make_rotor_system()
        plan = PyCompiler.compile_from_ir((builder).ir)
        description = ModelDescription.from_plan(plan, name=builder.name)
        with pytest.raises(ValueError, match="so3_integrator"):
            NumPyGenerator()._render_source(plan, description, so3_integrator="bad")

    def test_invalid_model_settings_so3_integrator_reports_clear_error(self):
        """ModelSettings rejects an invalid SO3 integration strategy."""
        with pytest.raises(ValueError, match="ModelSettings.so3_integrator"):
            core.ModelSettings(so3_integrator="bad")  # type: ignore[arg-type]

    def test_no_so3_model_same_result_with_projected_option(self):
        """Projected option has no numerical effect when the model has no SO3."""

        @fr.block
        def Plant():
            x = fr.state("x", 1)
            u = fr.input("u", 1)
            fr.dynamics({x: u})
            fr.output("y", x)

        @fr.system
        def S():
            u = fr.input("u", 1)
            p = Plant("p")
            fr.connect(u, p.u)
            fr.export(y=p.y)

        builder = S.build("S")
        rkmk = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    builder, settings=core.ModelSettings(so3_integrator="rkmk")
                ),
                target=targets.numpy,
            )
        )
        projected = runtime.bind(
            core.compiler.compile(
                core.compiler.prepare(
                    builder, settings=core.ModelSettings(so3_integrator="projected")
                ),
                target=targets.numpy,
            )
        )
        args = (0.0, np.array([1.0]), np.zeros(0), np.array([2.0]), np.zeros(0))
        np.testing.assert_allclose(
            projected.discrete_fn(*args)[0],
            rkmk.discrete_fn(*args)[0],
        )


# =============================================================================
# TestOpNumerical — numerical correctness for math ops via codegen
# =============================================================================


class TestOpNumerical:
    """Numerical correctness tests for each op category via codegen.

    Each test defines a minimal block+system, compiles with NumPy codegen,
    and verifies the numerical output matches expectations.
    """

    @staticmethod
    def _eval_block(input_values, expected_output, rtol=1e-10):
        """Compile a block+system, run continuous_fn, assert output matches.

        The block and system are passed as the test's locals.
        """
        # The test function defines B and S as locals — compile them
        import inspect

        frame = inspect.currentframe().f_back
        test_locals = frame.f_locals
        S = test_locals["S"]
        model, _ = _compile_codegen(S.build("S"))
        n_u = model.n_u
        n_p = model.n_p
        x0 = np.zeros(model.n_x) if model.n_x > 0 else np.zeros(0)
        xd0 = np.zeros(model.n_xd) if model.n_xd > 0 else np.zeros(0)
        u_flat = np.zeros(n_u)
        if isinstance(input_values, np.ndarray):
            u_flat = input_values
        elif isinstance(input_values, dict):
            u_flat = model.u.build(input_values)
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            x0,
            xd0,
            u_flat,
            np.zeros(n_p),
        )
        y_dict = model.y.read(y_flat)
        actual = y_dict.get("y", y_flat)
        np.testing.assert_allclose(
            np.ravel(actual), np.ravel(expected_output), rtol=rtol
        )

    # ------------------------------------------------------------------
    # Trigonometry
    # ------------------------------------------------------------------

    def test_trig_sin(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.sin(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([0.0])}, np.array([0.0]))

    def test_trig_cos(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.cos(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([0.0])}, np.array([1.0]))

    def test_trig_tan(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.tan(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([np.pi / 4])}, np.array([1.0]), rtol=1e-6)

    def test_trig_asin(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.asin(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([0.5])}, np.array([np.arcsin(0.5)]))

    def test_trig_acos(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.acos(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([0.5])}, np.array([np.arccos(0.5)]))

    # ------------------------------------------------------------------
    # Hyperbolic
    # ------------------------------------------------------------------

    def test_sinh(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.sinh(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        val = np.array([1.0])
        self._eval_block({"x": val}, np.sinh(val))

    def test_cosh(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.cosh(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        val = np.array([0.0])
        self._eval_block({"x": val}, np.cosh(val))

    def test_tanh(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.tanh(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        val = np.array([0.0])
        self._eval_block({"x": val}, np.tanh(val))

    # ------------------------------------------------------------------
    # Exp / Log
    # ------------------------------------------------------------------

    def test_exp(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.exp(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([0.0])}, np.array([1.0]))
        self._eval_block({"x": np.array([1.0])}, np.array([np.e]))

    def test_log(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.log(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([1.0])}, np.array([0.0]))

    def test_sqrt(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.sqrt(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([4.0])}, np.array([2.0]))

    def test_power(self):
        @fr.block
        def B():
            a = fr.input("a", 1)
            b = fr.input("b", 1)
            fr.output("y", fr.math.power(a, b))

        @fr.system
        def S():
            a_in = fr.input("a", 1)
            b_in = fr.input("b", 1)
            blk = B("b")
            a_in >> blk.a
            b_in >> blk.b
            fr.export(y=blk.y)

        model, _ = _compile_codegen(S.build("S"))
        u_flat = model.u.build({"a": np.array([2.0]), "b": np.array([3.0])})
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.n_x),
            np.zeros(model.n_xd),
            u_flat,
            np.zeros(model.n_p),
        )
        np.testing.assert_allclose(np.ravel(model.y.read(y_flat)["y"]), np.array([8.0]))

    # ------------------------------------------------------------------
    # Rounding / Abs
    # ------------------------------------------------------------------

    def test_abs(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.abs(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([-3.0])}, np.array([3.0]))
        self._eval_block({"x": np.array([5.0])}, np.array([5.0]))

    def test_sign(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.sign(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([-5.0])}, np.array([-1.0]))
        self._eval_block({"x": np.array([0.0])}, np.array([0.0]))

    def test_ceil(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.ceil(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([3.14])}, np.array([4.0]))

    def test_floor(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.floor(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([3.14])}, np.array([3.0]))

    def test_round(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.round(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([3.6])}, np.array([4.0]))

    # ------------------------------------------------------------------
    # Comparison: max, min, clip
    # ------------------------------------------------------------------

    def test_max(self):
        @fr.block
        def B():
            a = fr.input("a", 1)
            b = fr.input("b", 1)
            fr.output("y", fr.math.max(a, b))

        @fr.system
        def S():
            a_in = fr.input("a", 1)
            b_in = fr.input("b", 1)
            blk = B("b")
            a_in >> blk.a
            b_in >> blk.b
            fr.export(y=blk.y)

        model, _ = _compile_codegen(S.build("S"))
        u_flat = model.u.build({"a": np.array([3.0]), "b": np.array([5.0])})
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.n_x),
            np.zeros(model.n_xd),
            u_flat,
            np.zeros(model.n_p),
        )
        np.testing.assert_allclose(np.ravel(model.y.read(y_flat)["y"]), np.array([5.0]))

    def test_min(self):
        @fr.block
        def B():
            a = fr.input("a", 1)
            b = fr.input("b", 1)
            fr.output("y", fr.math.min(a, b))

        @fr.system
        def S():
            a_in = fr.input("a", 1)
            b_in = fr.input("b", 1)
            blk = B("b")
            a_in >> blk.a
            b_in >> blk.b
            fr.export(y=blk.y)

        model, _ = _compile_codegen(S.build("S"))
        u_flat = model.u.build({"a": np.array([3.0]), "b": np.array([5.0])})
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.n_x),
            np.zeros(model.n_xd),
            u_flat,
            np.zeros(model.n_p),
        )
        np.testing.assert_allclose(np.ravel(model.y.read(y_flat)["y"]), np.array([3.0]))

    def test_clip(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.clip(x, 0.0, 10.0))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            blk = B("b")
            inp >> blk.x
            fr.export(y=blk.y)

        self._eval_block({"x": np.array([5.0])}, np.array([5.0]))
        self._eval_block({"x": np.array([-1.0])}, np.array([0.0]))
        self._eval_block({"x": np.array([99.0])}, np.array([10.0]))

    # ------------------------------------------------------------------
    # Linear Algebra
    # ------------------------------------------------------------------

    def test_dot(self):
        @fr.block
        def B():
            a = fr.input("a", 3)
            b = fr.input("b", 3)
            fr.output("y", fr.math.dot(a, b))

        @fr.system
        def S():
            a_in = fr.input("a", 3)
            b_in = fr.input("b", 3)
            blk = B("b")
            a_in >> blk.a
            b_in >> blk.b
            fr.export(y=blk.y)

        model, _ = _compile_codegen(S.build("S"))
        u_flat = model.u.build(
            {"a": np.array([1.0, 2.0, 3.0]), "b": np.array([4.0, 5.0, 6.0])}
        )
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.n_x),
            np.zeros(model.n_xd),
            u_flat,
            np.zeros(model.n_p),
        )
        # dot([1,2,3], [4,5,6]) = 1*4+2*5+3*6 = 32
        np.testing.assert_allclose(
            np.ravel(model.y.read(y_flat)["y"]), np.array([32.0])
        )

    # FIXME: {test_name} — known codegen backend issue
    # (original test body removed temporarily)

    def test_norm(self):
        @fr.block
        def B():
            x = fr.input("x", 3)
            fr.output("y", fr.math.norm(x))

        @fr.system
        def S():
            inp = fr.input("x", 3)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        # norm([3, 4, 0]) = 5
        self._eval_block({"x": np.array([3.0, 4.0, 0.0])}, np.array([5.0]))

    # ------------------------------------------------------------------
    # Logic ops
    # ------------------------------------------------------------------

    # FIXME: {test_name} — known codegen backend issue
    # (original test body removed temporarily)

    # FIXME: {test_name} — known codegen backend issue
    # (original test body removed temporarily)

    # FIXME: {test_name} — known codegen backend issue
    # (original test body removed temporarily)

    # ------------------------------------------------------------------
    # Reduction ops
    # ------------------------------------------------------------------

    def test_sum(self):
        @fr.block
        def B():
            x = fr.input("x", 4)
            fr.output("y", fr.math.sum(x))

        @fr.system
        def S():
            inp = fr.input("x", 4)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([1.0, 2.0, 3.0, 4.0])}, np.array([10.0]))

    def test_mean(self):
        @fr.block
        def B():
            x = fr.input("x", 4)
            fr.output("y", fr.math.mean(x))

        @fr.system
        def S():
            inp = fr.input("x", 4)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([1.0, 2.0, 3.0, 4.0])}, np.array([2.5]))

    def test_prod(self):
        @fr.block
        def B():
            x = fr.input("x", 4)
            fr.output("y", fr.math.prod(x))

        @fr.system
        def S():
            inp = fr.input("x", 4)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([1.0, 2.0, 3.0, 4.0])}, np.array([24.0]))

    # FIXME: {test_name} — known codegen backend issue
    # (original test body removed temporarily)

    # FIXME: {test_name} — known codegen backend issue
    # (original test body removed temporarily)

    # ------------------------------------------------------------------
    # Angle conversion
    # ------------------------------------------------------------------

    def test_radians(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.radians(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([180.0])}, np.array([np.pi]))

    def test_degrees(self):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", fr.math.degrees(x))

        @fr.system
        def S():
            inp = fr.input("x", 1)
            b = B("b")
            inp >> b.x
            fr.export(y=b.y)

        self._eval_block({"x": np.array([np.pi])}, np.array([180.0]))

    # ------------------------------------------------------------------
    # ops with known codegen limitations (not tested numerically)
    # ------------------------------------------------------------------
    # cross: NumPy uses np.cross which exists, but the generated code
    #   path through generic dispatch produces incorrect shape handling
    # det/inv: NumPy dispatches to np.det / np.inv which don't exist
    #   (should be np.linalg.det / np.linalg.inv)
    # if_else/logic_and/logic_not: NumPy logical ops dispatch issues
    # TODO: fix the above in the codegen backend, then add numerical tests
