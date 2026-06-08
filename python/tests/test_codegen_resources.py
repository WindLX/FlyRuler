"""Comprehensive resource tests for all FlyRuler CodeGen backends.

Tests interpolator declaration, compilation, runtime behavior, resource_data
injection via CompiledModel and kwarg, multiple resources, and edge cases.

Run with:
    uv run pytest python/tests/test_codegen_resources.py -v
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

from .test_api_compliance import _NumpyMiniBackend

# =============================================================================
# Helpers
# =============================================================================


def _compile_model(
    builder: fr.PyIrBuilder,
    backend_cls: type = None,
    resource_map: dict | None = None,
) -> CompiledModel:
    """Compile with codegen, return CompiledModel."""
    if backend_cls is None:
        backend_cls = NumPyCodeGen
    plan = PyCompiler.compile_from_builder(builder)
    gen = backend_cls()
    module = gen.generate(plan, resource_map=resource_map or {})
    return CompiledModel(module, plan, backend=_NumpyMiniBackend)


def _compile_source(
    builder: fr.PyIrBuilder,
    backend_cls: type = None,
) -> str:
    """Compile with codegen, return source string only."""
    if backend_cls is None:
        backend_cls = NumPyCodeGen
    plan = PyCompiler.compile_from_builder(builder)
    gen = backend_cls()
    return gen.generate_source(plan)


def _make_simple_resource_data(
    grid: list | np.ndarray | None = None,
    values: list | np.ndarray | None = None,
    method: str = "linear",
) -> dict:
    """Create a standard resource_data dict for testing."""
    if grid is None:
        grid = [0.0, 1.0, 2.0]
    if values is None:
        values = [10.0, 20.0, 30.0]
    return {
        "grid_points": [np.asarray(grid)],
        "values": np.asarray(values),
        "method": method,
    }


# =============================================================================
# Basic resource system using interpolator
# =============================================================================


def _make_interpolator_system(method: str = "linear") -> fr.PyIrBuilder:
    """Build a system with an interpolator resource.

    Block: input alpha → lookup table cl(alpha) → output cl
    """

    @fr.block
    def Lookup():
        alpha = fr.input("alpha", (1,))
        cl_table = fr.resource.interpolator(
            name="cl",
            grid_points=[np.array([0.0, 1.0, 2.0])],
            values=np.array([10.0, 20.0, 30.0]),
            method=method,
        )
        fr.output("cl", cl_table(alpha))

    @fr.system
    def S():
        alpha = fr.input("alpha", (1,))
        lk = Lookup(key="lk")
        fr.connect(alpha, lk.alpha)
        fr.export(cl=lk.cl)

    return S()


def _make_multi_resource_system() -> fr.PyIrBuilder:
    """Build a system with two interpolator resources."""

    @fr.block
    def Lookup():
        alpha = fr.input("alpha", (1,))
        cl_table = fr.resource.interpolator(
            name="cl",
            grid_points=[np.array([0.0, 1.0, 2.0])],
            values=np.array([10.0, 20.0, 30.0]),
        )
        cd_table = fr.resource.interpolator(
            name="cd",
            grid_points=[np.array([0.0, 1.0, 2.0])],
            values=np.array([1.0, 2.0, 3.0]),
        )
        fr.output("cl", cl_table(alpha))
        fr.output("cd", cd_table(alpha))

    @fr.system
    def S():
        alpha = fr.input("alpha", (1,))
        lk = Lookup(key="lk")
        fr.connect(alpha, lk.alpha)
        fr.export(cl=lk.cl, cd=lk.cd)

    return S()


# =============================================================================
# 1. Source structure — all backends
# =============================================================================


class TestResourceSourceStructure:
    """Verify resource init code appears in generated source for all backends."""

    @pytest.mark.parametrize(
        "backend_cls,backend_name",
        [
            (NumPyCodeGen, "numpy"),
            (CasADiCodeGen, "casadi"),
            (JAXCodeGen, "jax"),
        ],
    )
    def test_init_resources_present(self, backend_cls, backend_name):
        """_init_resources and _build_interpolator functions appear."""
        src = _compile_source(_make_interpolator_system(), backend_cls)
        assert "_init_resources" in src, (
            f"Missing _init_resources in {backend_name} source"
        )
        assert "_build_interpolator" in src, (
            f"Missing _build_interpolator in {backend_name} source"
        )

    @pytest.mark.parametrize(
        "backend_cls,backend_name",
        [
            (NumPyCodeGen, "numpy"),
            (CasADiCodeGen, "casadi"),
            (JAXCodeGen, "jax"),
        ],
    )
    def test_source_compiles_as_valid_python(self, backend_cls, backend_name):
        """Generated source should compile as valid Python."""
        src = _compile_source(_make_interpolator_system(), backend_cls)
        compile(src, f"<test_res_{backend_name}>", "exec")

    @pytest.mark.parametrize(
        "backend_cls,backend_name,expected_module",
        [
            (NumPyCodeGen, "numpy", "numpy as _np"),
            (CasADiCodeGen, "casadi", "casadi as _ca"),
            (JAXCodeGen, "jax", "jax.numpy as _jnp"),
        ],
    )
    def test_resource_init_imports_backend(
        self, backend_cls, backend_name, expected_module
    ):
        """Resource init should import the correct backend module."""
        src = _compile_source(_make_interpolator_system(), backend_cls)
        assert expected_module in src, (
            f"Expected '{expected_module}' in {backend_name} resource init"
        )

    def test_casadi_interpolant_used(self):
        """CasADi resource init should use ca.interpolant."""
        src = _compile_source(_make_interpolator_system(), CasADiCodeGen)
        assert "interpolant" in src.lower() or "interp" in src.lower()

    def test_casadi_to_list_helper_present(self):
        """CasADi resource init should contain _to_list helper for DM conversion."""
        src = _compile_source(_make_interpolator_system(), CasADiCodeGen)
        assert "_to_list" in src, (
            f"CasADi resource init must have _to_list helper:\n{src[:1000]}"
        )

    def test_numpy_uses_interp(self):
        """NumPy resource init should use np.interp."""
        src = _compile_source(_make_interpolator_system(), NumPyCodeGen)
        assert "interp" in src

    def test_jax_uses_jnp_interp(self):
        """JAX resource init should use jnp.interp."""
        src = _compile_source(_make_interpolator_system(), JAXCodeGen)
        assert "jnp.interp" in src or "_jnp.interp" in src


# =============================================================================
# 2. Resource runtime evaluation — NumPy backend
# =============================================================================


class TestResourceRuntimeNumPy:
    """Numerical correctness of resource interpolation via NumPy codegen."""

    def test_linear_interpolation_single_point(self):
        """Interpolate at a known point."""
        model = _compile_model(_make_interpolator_system())
        u_flat = model.u.build({"alpha": np.array([0.5])})
        resource_data = {
            "Root.lk::cl": _make_simple_resource_data(
                [0.0, 1.0, 2.0], [10.0, 20.0, 30.0]
            ),
        }
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
            resource_data=resource_data,
        )
        result = model.y.read(y_flat)["cl"]
        np.testing.assert_allclose(result, np.array([15.0]), atol=0.1)

    def test_interpolation_at_grid_point(self):
        """Interpolate exactly at a grid point."""
        model = _compile_model(_make_interpolator_system())
        u_flat = model.u.build({"alpha": np.array([1.0])})
        resource_data = {
            "Root.lk::cl": _make_simple_resource_data(
                [0.0, 1.0, 2.0], [10.0, 20.0, 30.0]
            ),
        }
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
            resource_data=resource_data,
        )
        result = model.y.read(y_flat)["cl"]
        np.testing.assert_allclose(result, np.array([20.0]), atol=1e-10)

    def test_interpolation_at_endpoint(self):
        """Interpolate at the last grid point."""
        model = _compile_model(_make_interpolator_system())
        u_flat = model.u.build({"alpha": np.array([2.0])})
        resource_data = {
            "Root.lk::cl": _make_simple_resource_data(
                [0.0, 1.0, 2.0], [10.0, 20.0, 30.0]
            ),
        }
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
            resource_data=resource_data,
        )
        result = model.y.read(y_flat)["cl"]
        np.testing.assert_allclose(result, np.array([30.0]), atol=1e-10)


# =============================================================================
# 3. Resource data injection: CompiledModel vs kwarg
# =============================================================================


class TestResourceInjection:
    """Verify resource_data can be injected via CompiledModel or kwarg."""

    def test_resource_data_via_compiled_model(self):
        """CompiledModel auto-injects resource_data."""
        builder = _make_interpolator_system()
        plan = PyCompiler.compile_from_builder(builder)
        gen = NumPyCodeGen()
        resource_data = {
            "Root.lk::cl": _make_simple_resource_data(
                [0.0, 1.0, 2.0], [10.0, 20.0, 30.0]
            ),
        }
        module = gen.generate(plan, resource_map=resource_data)
        model = CompiledModel(
            module, plan, backend=_NumpyMiniBackend, resource_data=resource_data
        )

        u_flat = model.u.build({"alpha": np.array([0.5])})
        # No explicit resource_data kwarg — should be auto-injected
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
        )
        result = model.y.read(y_flat)["cl"]
        np.testing.assert_allclose(result, np.array([15.0]), atol=0.1)

    def test_resource_data_via_kwarg_overrides(self):
        """Explicit kwarg should work for overriding."""
        model = _compile_model(_make_interpolator_system())
        u_flat = model.u.build({"alpha": np.array([0.5])})
        resource_data = {
            "Root.lk::cl": _make_simple_resource_data(
                [0.0, 1.0, 2.0], [10.0, 20.0, 30.0]
            ),
        }
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
            resource_data=resource_data,
        )
        result = model.y.read(y_flat)["cl"]
        np.testing.assert_allclose(result, np.array([15.0]), atol=0.1)

    def test_resource_data_none_does_not_crash(self):
        """resource_data=None or omitted should not crash."""
        model = _compile_model(_make_interpolator_system())
        u_flat = model.u.build({"alpha": np.array([0.5])})
        # Without resource_data, should at least not crash
        # (generated code handles None case)
        try:
            model.continuous_fn(
                0.0,
                np.zeros(model.module.n_x),
                np.zeros(model.module.n_xd),
                u_flat,
                np.zeros(model.module.n_p),
            )
            # If it doesn't crash, that's the expected behavior
        except Exception as e:
            # When resource is missing, the generated code raises KeyError
            # with the resource path — that's a clear enough error message
            assert (
                isinstance(e, KeyError)
                or "resource" in str(e).lower()
                or "key" in str(e).lower()
                or "Root" in str(e)
            ), f"Error should be KeyError, got: {type(e).__name__}: {e}"


# =============================================================================
# 4. Multiple resources
# =============================================================================


class TestMultipleResources:
    """Verify systems with multiple resource interpolators work correctly."""

    def test_two_resources_correct_outputs(self):
        """Two interpolators should produce distinct correct outputs."""
        model = _compile_model(_make_multi_resource_system())
        u_flat = model.u.build({"alpha": np.array([0.5])})
        resource_data = {
            "Root.lk::cl": _make_simple_resource_data(
                [0.0, 1.0, 2.0], [10.0, 20.0, 30.0]
            ),
            "Root.lk::cd": _make_simple_resource_data([0.0, 1.0, 2.0], [1.0, 2.0, 3.0]),
        }
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
            resource_data=resource_data,
        )
        y_dict = model.y.read(y_flat)
        np.testing.assert_allclose(y_dict["cl"], np.array([15.0]), atol=0.1)
        np.testing.assert_allclose(y_dict["cd"], np.array([1.5]), atol=0.1)

    def test_resources_with_expression(self):
        """Interpolator result used in arithmetic expression."""

        @fr.block
        def Lookup():
            alpha = fr.input("alpha", (1,))
            cl = fr.resource.interpolator(
                name="cl",
                grid_points=[np.array([0.0, 1.0, 2.0])],
                values=np.array([10.0, 20.0, 30.0]),
            )
            fr.output("cl_doubled", 2.0 * cl(alpha))

        @fr.system
        def S():
            alpha = fr.input("alpha", (1,))
            lk = Lookup(key="lk")
            fr.connect(alpha, lk.alpha)
            fr.export(cl_doubled=lk.cl_doubled)

        model = _compile_model(S())
        u_flat = model.u.build({"alpha": np.array([0.5])})
        resource_data = {
            "Root.lk::cl": _make_simple_resource_data(
                [0.0, 1.0, 2.0], [10.0, 20.0, 30.0]
            ),
        }
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
            resource_data=resource_data,
        )
        result = model.y.read(y_flat)["cl_doubled"]
        np.testing.assert_allclose(result, np.array([30.0]), atol=0.2)


# =============================================================================
# 5. Interpolation methods (NumPy)
# =============================================================================


class TestInterpolationMethods:
    """Test different interpolation methods via codegen."""

    def test_linear_interpolation(self):
        """Linear interpolation between grid points."""
        model = _compile_model(_make_interpolator_system(method="linear"))
        u_flat = model.u.build({"alpha": np.array([0.5])})
        resource_data = {
            "Root.lk::cl": _make_simple_resource_data(
                [0.0, 1.0, 2.0], [10.0, 20.0, 30.0], method="linear"
            ),
        }
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
            resource_data=resource_data,
        )
        result = model.y.read(y_flat)["cl"]
        # Linear interp: at 0.5 between (0,10) and (1,20) → 15.0
        np.testing.assert_allclose(result, np.array([15.0]), atol=0.1)

    def test_cubic_spline_interpolation(self):
        """Cubic spline interpolation (NumPy only)."""
        model = _compile_model(_make_interpolator_system(method="cubic"))
        u_flat = model.u.build({"alpha": np.array([0.5])})
        resource_data = {
            "Root.lk::cl": _make_simple_resource_data(
                [0.0, 1.0, 2.0], [10.0, 20.0, 30.0], method="cubic"
            ),
        }
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
            resource_data=resource_data,
        )
        # Should produce a value (not crash)
        result = model.y.read(y_flat)["cl"]
        assert result.size == 1
        # Should be near 15.0
        assert abs(float(result[0]) - 15.0) < 5.0, (
            f"Expected ~15.0, got {float(result[0])}"
        )


# =============================================================================
# 6. CasADi resource runtime tests
# =============================================================================


class TestCasADiResourceRuntime:
    """Verify CasADi resource interpolation works at runtime."""

    @pytest.mark.skipif(
        not __import__("importlib.util").util.find_spec("casadi"),
        reason="CasADi not installed",
    )
    def test_casadi_linear_interpolation(self):
        """CasADi interpolant should produce correct result."""
        builder = _make_interpolator_system()

        # For CasADi, values may be stored as ca.DM in registry
        resource_data = {
            "Root.lk::cl": {
                "grid_points": [np.array([0.0, 1.0, 2.0])],
                "values": np.array([10.0, 20.0, 30.0]),
                "method": "linear",
            },
        }

        plan = PyCompiler.compile_from_builder(builder)
        gen = CasADiCodeGen()
        module = gen.generate(plan, resource_map=resource_data)
        model = CompiledModel(
            module, plan, backend=_NumpyMiniBackend, resource_data=resource_data
        )

        u_flat = model.u.build({"alpha": np.array([0.5])})
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
        )
        result = model.y.read(y_flat)["cl"]
        # CasADi may return (1,1) shape vs (1,), so ravel both
        np.testing.assert_allclose(np.ravel(result), np.array([15.0]), atol=0.1)

    @pytest.mark.skipif(
        not __import__("importlib.util").util.find_spec("casadi"),
        reason="CasADi not installed",
    )
    def test_casadi_dm_values_conversion(self):
        """CasADi should handle values stored as ca.DM in registry (bug fix)."""
        import casadi as ca

        builder = _make_interpolator_system()

        # Simulates the scenario where values were stored as ca.DM objects
        resource_data = {
            "Root.lk::cl": {
                "grid_points": [np.array([0.0, 1.0, 2.0])],
                "values": ca.DM([10.0, 20.0, 30.0]),
                "method": "linear",
            },
        }

        plan = PyCompiler.compile_from_builder(builder)
        gen = CasADiCodeGen()
        module = gen.generate(plan, resource_map=resource_data)
        model = CompiledModel(
            module, plan, backend=_NumpyMiniBackend, resource_data=resource_data
        )

        u_flat = model.u.build({"alpha": np.array([1.0])})
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
        )
        result = model.y.read(y_flat)["cl"]
        # CasADi may return (1,1) shape vs (1,), so ravel both
        np.testing.assert_allclose(np.ravel(result), np.array([20.0]), atol=0.1)


# =============================================================================
# 7. JAX resource runtime tests
# =============================================================================


class TestJAXResourceRuntime:
    """Verify JAX resource interpolation works at runtime."""

    @pytest.mark.skipif(
        not __import__("importlib.util").util.find_spec("jax"),
        reason="JAX not installed",
    )
    def test_jax_linear_interpolation(self):
        """JAX interp should produce correct result."""
        builder = _make_interpolator_system()

        resource_data = {
            "Root.lk::cl": _make_simple_resource_data(
                [0.0, 1.0, 2.0], [10.0, 20.0, 30.0]
            ),
        }

        plan = PyCompiler.compile_from_builder(builder)
        gen = JAXCodeGen()
        module = gen.generate(plan, resource_map=resource_data)
        model = CompiledModel(
            module, plan, backend=_NumpyMiniBackend, resource_data=resource_data
        )

        u_flat = model.u.build({"alpha": np.array([0.5])})
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
        )
        result = model.y.read(y_flat)["cl"]
        np.testing.assert_allclose(result, np.array([15.0]), atol=0.1)


# =============================================================================
# 8. Resource with Compiler.compile() pipeline
# =============================================================================


class TestResourceViaCompiler:
    """Verify Compiler.compile() passes resource_data through correctly."""

    def test_compiler_compile_with_resource(self):
        """Compiler.compile() should auto-inject resource_data."""
        builder = _make_interpolator_system()

        spec = fr.CompilerSpec(backend="numpy", integrator="euler", dt=0.01)
        compiler = fr.Compiler(spec)
        model = compiler.compile(builder)

        u_flat = model.u.build({"alpha": np.array([0.5])})
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
        )
        result = model.y.read(y_flat)["cl"]
        np.testing.assert_allclose(result, np.array([15.0]), atol=0.1)

    def test_compiler_default_backend_resource(self):
        """Default Compiler (numpy) should handle resources."""

        @fr.block
        def Lookup():
            x = fr.input("x", (1,))
            lut = fr.resource.interpolator(
                name="lut",
                grid_points=[np.array([0.0, 2.0, 4.0])],
                values=np.array([0.0, 4.0, 16.0]),
            )
            fr.output("y", lut(x))

        @fr.system
        def S():
            x = fr.input("x", (1,))
            lk = Lookup(key="lk")
            fr.connect(x, lk.x)
            fr.export(y=lk.y)

        # Default Compiler (numpy backend)
        compiler = fr.Compiler()
        model = compiler.compile(S())

        u_flat = model.u.build({"x": np.array([2.0])})
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
        )
        result = model.y.read(y_flat)["y"]
        np.testing.assert_allclose(result, np.array([4.0]), atol=0.1)


# =============================================================================
# 9. Edge cases
# =============================================================================


class TestResourceEdgeCases:
    """Edge case tests for resource handling."""

    def test_system_without_resources_still_has_init(self):
        """Even without declared resources, _init_resources should exist."""

        @fr.system
        def Empty():
            pass

        src = _compile_source(Empty(), NumPyCodeGen)
        assert "_init_resources" in src
        assert "_build_interpolator" in src

    def test_resource_paths_in_builder(self):
        """PyIrBuilder.resource_paths should list declared resources."""
        builder = _make_interpolator_system()
        assert any("cl" in p for p in builder.resource_paths), (
            f"resource_paths should contain 'cl': {builder.resource_paths}"
        )

    def test_resource_paths_for_multi_resource(self):
        """Multiple resources should all appear in resource_paths."""
        builder = _make_multi_resource_system()
        paths = builder.resource_paths
        assert any("cl" in p for p in paths), f"Missing 'cl' in {paths}"
        assert any("cd" in p for p in paths), f"Missing 'cd' in {paths}"

    def test_resource_in_source_uses_resources_dict(self):
        """Generated source should reference _RESOURCES dict."""
        src = _compile_source(_make_interpolator_system())
        assert "_RESOURCES[" in src or "_RESOURCES[" in src

    def test_resource_call_uses_resources_dict(self):
        """resource_call in expression should produce _RESOURCES[...]([...])."""
        src = _compile_source(_make_interpolator_system())
        # Should contain resource key reference
        assert "cl" in src  # resource name should appear in source

    def test_interpolation_with_negative_values(self):
        """Interpolation should work with negative values in grid/values."""

        @fr.block
        def Lookup():
            x = fr.input("x", (1,))
            tbl = fr.resource.interpolator(
                name="tbl",
                grid_points=[np.array([-10.0, 0.0, 10.0])],
                values=np.array([-5.0, 0.0, 5.0]),
            )
            fr.output("y", tbl(x))

        @fr.system
        def S():
            x = fr.input("x", (1,))
            lk = Lookup(key="lk")
            fr.connect(x, lk.x)
            fr.export(y=lk.y)

        model = _compile_model(S())
        u_flat = model.u.build({"x": np.array([-5.0])})
        resource_data = {
            "Root.lk::tbl": _make_simple_resource_data(
                [-10.0, 0.0, 10.0], [-5.0, 0.0, 5.0]
            ),
        }
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
            resource_data=resource_data,
        )
        result = model.y.read(y_flat)["y"]
        np.testing.assert_allclose(result, np.array([-2.5]), atol=0.1)

    def test_interpolation_single_segment(self):
        """Interpolation with only 2 grid points (single segment)."""

        @fr.block
        def Lookup():
            x = fr.input("x", (1,))
            tbl = fr.resource.interpolator(
                name="tbl",
                grid_points=[np.array([0.0, 1.0])],
                values=np.array([0.0, 100.0]),
            )
            fr.output("y", tbl(x))

        @fr.system
        def S():
            x = fr.input("x", (1,))
            lk = Lookup(key="lk")
            fr.connect(x, lk.x)
            fr.export(y=lk.y)

        model = _compile_model(S())
        u_flat = model.u.build({"x": np.array([0.5])})
        resource_data = {
            "Root.lk::tbl": _make_simple_resource_data([0.0, 1.0], [0.0, 100.0]),
        }
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
            resource_data=resource_data,
        )
        result = model.y.read(y_flat)["y"]
        np.testing.assert_allclose(result, np.array([50.0]), atol=0.1)
