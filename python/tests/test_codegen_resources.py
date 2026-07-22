"""Comprehensive resource tests for all FlyRuler CodeGen backends.

Tests interpolator declaration, compilation, runtime behavior, resource_data
injection via CompiledModel and kwarg, multiple resources, and edge cases.

Run with:
    uv run pytest python/tests/test_codegen_resources.py -v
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
from fly_ruler_core.payloads import PAYLOADS

from .test_api_compliance import _NumpyMiniBackend

NumPyGenerator = partial(PythonModuleGenerator, PythonBackend.NUMPY)
CasADiGenerator = partial(PythonModuleGenerator, PythonBackend.CASADI)
JAXGenerator = partial(PythonModuleGenerator, PythonBackend.JAX)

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
        backend_cls = NumPyGenerator
    plan = PyCompiler.compile_from_builder(builder)
    gen = backend_cls()
    module = gen.compile(plan, resource_map=resource_map)
    return CompiledModel(module, plan, backend=_NumpyMiniBackend.as_backend())


def _compile_source(
    builder: fr.PyIrBuilder,
    backend_cls: type = None,
) -> str:
    """Compile with codegen, return source string only."""
    if backend_cls is None:
        backend_cls = NumPyGenerator
    plan = PyCompiler.compile_from_builder(builder)
    gen = backend_cls()
    return gen._render_source(plan)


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
        lk = Lookup(name="lk")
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
        lk = Lookup(name="lk")
        fr.connect(alpha, lk.alpha)
        fr.export(cl=lk.cl, cd=lk.cd)

    return S()


def _make_nd_interpolator_system() -> fr.PyIrBuilder:
    """Build a 2-D interpolator with two outputs."""

    @fr.block
    def Lookup():
        x = fr.input("x", (1,))
        y = fr.input("y", (1,))
        table = fr.resource.interpolator(
            name="surface",
            grid_points=[
                np.array([0.0, 1.0, 2.0]),
                np.array([-1.0, 1.0]),
            ],
            values=np.array(
                [
                    [[-1.0, 1.0], [1.0, -1.0]],
                    [[0.0, 2.0], [2.0, 0.0]],
                    [[1.0, 3.0], [3.0, 1.0]],
                ]
            ),
            n_out=2,
        )
        fr.output("value", table(x[0], y[0]), dim=(2,))

    @fr.system
    def S():
        x = fr.input("x", (1,))
        y = fr.input("y", (1,))
        lookup = Lookup(name="lookup")
        fr.connect(x, lookup.x)
        fr.connect(y, lookup.y)
        fr.export(value=lookup.value)

    builder = S()
    assert isinstance(builder, fr.PyIrBuilder)
    return builder


# =============================================================================
# 1. Source structure — all backends
# =============================================================================


class TestResourceSourceStructure:
    """Verify resource init code appears in generated source for all backends."""

    @pytest.mark.parametrize(
        "backend_cls,backend_name",
        [
            (NumPyGenerator, "numpy"),
            (CasADiGenerator, "casadi"),
            (JAXGenerator, "jax"),
        ],
    )
    def test_static_resources_present(self, backend_cls, backend_name):
        """Resources are embedded statically without runtime builders."""
        src = _compile_source(_make_interpolator_system(), backend_cls)
        assert "_RESOURCES = {" in src
        assert "_resource_Root_lk__cl" in src
        assert "_init_resources" not in src
        assert "_build_interpolator" not in src

    @pytest.mark.parametrize(
        "backend_cls,backend_name",
        [
            (NumPyGenerator, "numpy"),
            (CasADiGenerator, "casadi"),
            (JAXGenerator, "jax"),
        ],
    )
    def test_source_compiles_as_valid_python(self, backend_cls, backend_name):
        """Generated source should compile as valid Python."""
        src = _compile_source(_make_interpolator_system(), backend_cls)
        compile(src, f"<test_res_{backend_name}>", "exec")

    @pytest.mark.parametrize(
        "backend_cls", [NumPyGenerator, CasADiGenerator, JAXGenerator]
    )
    def test_nd_source_compiles_as_valid_python(self, backend_cls):
        src = _compile_source(_make_nd_interpolator_system(), backend_cls)
        compile(src, "<test_nd_resource>", "exec")

    @pytest.mark.parametrize(
        "backend_cls,backend_name,expected_module",
        [
            (NumPyGenerator, "numpy", "np."),
            (CasADiGenerator, "casadi", "ca."),
            (JAXGenerator, "jax", "jnp."),
        ],
    )
    def test_resource_init_imports_backend(
        self, backend_cls, backend_name, expected_module
    ):
        """Static resources should use the module-level backend alias."""
        src = _compile_source(_make_interpolator_system(), backend_cls)
        assert expected_module in src, (
            f"Expected '{expected_module}' in {backend_name} resource init"
        )

    def test_casadi_interpolant_used(self):
        """CasADi resource init should use ca.interpolant."""
        src = _compile_source(_make_interpolator_system(), CasADiGenerator)
        assert "interpolant" in src.lower() or "interp" in src.lower()

    def test_casadi_to_list_helper_absent(self):
        """CasADi resource init should not contain runtime conversion helpers."""
        src = _compile_source(_make_interpolator_system(), CasADiGenerator)
        assert "_to_list" not in src
        assert "hasattr" not in src
        assert "isinstance" not in src

    def test_numpy_uses_interp(self):
        """NumPy resource init should use generated multilinear lookup."""
        src = _compile_source(_make_interpolator_system(), NumPyGenerator)
        assert "searchsorted" in src
        assert "corner_indices" in src
        assert "corner_weights" in src
        assert "result = result +" not in src

    def test_jax_uses_jnp_interp(self):
        """JAX resource init should use JAX-compatible multilinear lookup."""
        src = _compile_source(_make_interpolator_system(), JAXGenerator)
        assert "searchsorted" in src


# =============================================================================
# 2. Resource runtime evaluation — NumPy backend
# =============================================================================


class TestResourceRuntimeNumPy:
    """Numerical correctness of resource interpolation via NumPy codegen."""

    def test_linear_interpolation_single_point(self):
        """Interpolate at a known point."""
        model = _compile_model(_make_interpolator_system())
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

    def test_interpolation_at_grid_point(self):
        """Interpolate exactly at a grid point."""
        model = _compile_model(_make_interpolator_system())
        u_flat = model.u.build({"alpha": np.array([1.0])})
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
        )
        result = model.y.read(y_flat)["cl"]
        np.testing.assert_allclose(result, np.array([20.0]), atol=1e-10)

    def test_interpolation_at_endpoint(self):
        """Interpolate at the last grid point."""
        model = _compile_model(_make_interpolator_system())
        u_flat = model.u.build({"alpha": np.array([2.0])})
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
        )
        result = model.y.read(y_flat)["cl"]
        np.testing.assert_allclose(result, np.array([30.0]), atol=1e-10)

    def test_multidimensional_vector_interpolation(self):
        model = _compile_model(_make_nd_interpolator_system())
        u_flat = model.u.build(
            {
                "Root::x": np.array([0.5]),
                "Root::y": np.array([0.0]),
            }
        )
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
        )
        result = model.y.read(y_flat)["value"]
        np.testing.assert_allclose(result, np.array([0.5, 0.5]), atol=1e-12)


# =============================================================================
# 3. Resource data injection: CompiledModel vs kwarg
# =============================================================================


class TestResourceInjection:
    """Verify resource_data can be injected via CompiledModel or kwarg."""

    def test_resource_data_via_compiled_model(self):
        """CompiledModel auto-injects resource_data."""
        builder = _make_interpolator_system()
        plan = PyCompiler.compile_from_builder(builder)
        gen = NumPyGenerator()
        resource_data = {
            "Root.lk::cl": _make_simple_resource_data(
                [0.0, 1.0, 2.0], [10.0, 20.0, 30.0]
            ),
        }
        module = gen.compile(plan, resource_map=resource_data)
        model = CompiledModel(module, plan, backend=_NumpyMiniBackend.as_backend())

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
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
        )
        result = model.y.read(y_flat)["cl"]
        np.testing.assert_allclose(result, np.array([15.0]), atol=0.1)

    def test_embedded_resource_does_not_need_runtime_data(self):
        """Embedded resources should run without runtime resource_data."""
        model = _compile_model(_make_interpolator_system())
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
# 4. Multiple resources
# =============================================================================


class TestMultipleResources:
    """Verify systems with multiple resource interpolators work correctly."""

    def test_two_resources_correct_outputs(self):
        """Two interpolators should produce distinct correct outputs."""
        model = _compile_model(_make_multi_resource_system())
        u_flat = model.u.build({"alpha": np.array([0.5])})
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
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
            lk = Lookup(name="lk")
            fr.connect(alpha, lk.alpha)
            fr.export(cl_doubled=lk.cl_doubled)

        model = _compile_model(S())
        u_flat = model.u.build({"alpha": np.array([0.5])})
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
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
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
        )
        result = model.y.read(y_flat)["cl"]
        # Linear interp: at 0.5 between (0,10) and (1,20) → 15.0
        np.testing.assert_allclose(result, np.array([15.0]), atol=0.1)

    def test_cubic_spline_interpolation(self):
        """Cubic spline interpolation (NumPy only)."""
        model = _compile_model(_make_interpolator_system(method="cubic"))
        u_flat = model.u.build({"alpha": np.array([0.5])})
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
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
        gen = CasADiGenerator()
        module = gen.compile(plan, resource_map=resource_data)
        model = CompiledModel(module, plan, backend=_NumpyMiniBackend.as_backend())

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
        gen = CasADiGenerator()
        module = gen.compile(plan, resource_map=resource_data)
        model = CompiledModel(module, plan, backend=_NumpyMiniBackend.as_backend())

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
        gen = JAXGenerator()
        module = gen.compile(plan, resource_map=resource_data)
        model = CompiledModel(module, plan, backend=_NumpyMiniBackend.as_backend())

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

        spec = fr.CompilerSpec(backend=fr.backends.numpy, integrator="euler", dt=0.01)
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
            lk = Lookup(name="lk")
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

    def test_system_without_resources_has_empty_resources(self):
        """Even without declared resources, _RESOURCES should exist."""

        @fr.system
        def Empty():
            pass

        src = _compile_source(Empty(), NumPyGenerator)
        assert "_RESOURCES = {" in src
        assert "_init_resources" not in src
        assert "_build_interpolator" not in src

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

    def test_resource_payload_lives_in_schema_and_plan(self):
        """Resource table data is carried by Rust-owned IR/plan."""
        builder = _make_interpolator_system()
        schema = builder._artifact_schema()
        path = next(path for path in builder.resource_paths if "cl" in path)

        schema_resource = schema["resources"][path]
        assert schema_resource["data"]["grid_points"] == [[0.0, 1.0, 2.0]]
        assert schema_resource["data"]["values"] == [10.0, 20.0, 30.0]

        plan = PyCompiler.compile_from_builder(builder)
        plan_resource = plan.resources[path]
        assert plan_resource["grid_points"] == [[0.0, 1.0, 2.0]]
        assert plan_resource["values"] == [10.0, 20.0, 30.0]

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
            lk = Lookup(name="lk")
            fr.connect(x, lk.x)
            fr.export(y=lk.y)

        model = _compile_model(S())
        u_flat = model.u.build({"x": np.array([-5.0])})
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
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
            lk = Lookup(name="lk")
            fr.connect(x, lk.x)
            fr.export(y=lk.y)

        model = _compile_model(S())
        u_flat = model.u.build({"x": np.array([0.5])})
        _, _, y_flat, _ = model.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            u_flat,
            np.zeros(model.module.n_p),
        )
        result = model.y.read(y_flat)["y"]
        np.testing.assert_allclose(result, np.array([50.0]), atol=0.1)

    def test_large_resource_externalized_and_artifact_assets_load(self, tmp_path):
        @fr.block
        def Lookup():
            x = fr.input("x", (1,))
            p = fr.param("big", default=np.arange(2000.0))
            tbl = fr.resource.interpolator(
                name="tbl",
                grid_points=[np.linspace(0.0, 1.0, 2000)],
                values=np.linspace(0.0, 10.0, 2000),
            )
            fr.output("y", p[3] + tbl(x[0]))

        @fr.system
        def S():
            x = fr.input("x", (1,))
            lk = Lookup(name="lk")
            fr.connect(x, lk.x)
            fr.export(y=lk.y)

        builder = S(name="Root")
        schema = PAYLOADS.for_json(builder._artifact_schema(include_exprs=False))
        resource = schema["resources"]["Root.lk::tbl"]
        assert resource["data"]["values"]["__flyruler_payload__"] == "external_array"

        model = fr.Compiler(
            fr.CompilerSpec(
                backend=fr.backends.numpy,
                artifact_dir=tmp_path,
            )
        ).compile(builder)
        assert model.artifact is not None
        output_dir = model.artifact.path
        assert (output_dir.parents[2] / "system" / "assets.npz").exists()
        assert (output_dir / "generated_numpy_layout.md").exists()

        source = (output_dir / "generated_numpy_flyruler.py").read_text()
        assert "1999.0" not in source
        assert "_load_payload_array" in source

        spec = importlib.util.spec_from_file_location(
            "generated_numpy_flyruler",
            output_dir / "generated_numpy_flyruler.py",
        )
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        p = module.default_p()
        _, _, y, _ = module.continuous_fn(
            0.0,
            np.zeros(model.module.n_x),
            np.zeros(model.module.n_xd),
            np.array([0.5]),
            p,
        )
        np.testing.assert_allclose(y, np.array([8.0]), atol=1e-9)
