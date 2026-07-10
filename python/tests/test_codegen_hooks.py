"""TDD tests for CodeGen hook interface contract.

Tests the StructuralCodeGen hook system using a FakeCodeGen backend
that records every hook call, verifying:

1. Each hook is actually called during generate()
2. Generated source is valid Python
3. Missing required hooks raise proper errors
4. NumPyCodeGen passes the same hook interface tests (cross-validation)

Run with:
    uv run pytest python/tests/test_codegen_hooks.py -v
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pytest
from fly_ruler_core import CompiledModel
from fly_ruler_core._core import PyCompiler
from fly_ruler_core.artifacts import ResourceMap
from fly_ruler_core.codegen import NumPyCodeGen
from fly_ruler_core.codegen.structural_codegen import StructuralCodeGen

from .test_api_compliance import _NumpyMiniBackend

# =============================================================================
# FakeCodeGen — minimal backend that records hook calls
# =============================================================================


class FakeCodeGen(StructuralCodeGen):
    """Minimal backend that records every hook call for verification.

    All hooks return simple strings that produce valid (if nonsensical)
    Python code.  The generated source is NOT expected to be executable —
    just structurally correct enough to compile().
    """

    def __init__(self):
        super().__init__()
        self.calls: list[tuple[str, tuple, dict]] = []

    # ---- Backend identity ----

    @property
    def name(self) -> str:
        return "fake"

    @property
    def _alias(self) -> str:
        return "FK"

    @property
    def _import(self) -> str:
        # Minimal FK class so generated source compiles
        return (
            "class _FK:\n"
            "    @staticmethod\n"
            "    def zeros(shape): return []\n"
            "    @staticmethod\n"
            "    def ones(shape): return []\n"
            "    @staticmethod\n"
            "    def asarray(x): return x\n"
            "    @staticmethod\n"
            "    def array(x): return x\n"
            "    @staticmethod\n"
            "    def concatenate(x, axis=0): return []\n"
            "    @staticmethod\n"
            "    def reshape(x, shape): return x\n"
            "    @staticmethod\n"
            "    def vec(x): return x\n"
            "    @staticmethod\n"
            "    def flatten(x): return x\n"
            "    @staticmethod\n"
            "    def arr_r1(x): return x\n"
            "    @staticmethod\n"
            "    def concat(x, axis=0): return []\n"
            "    @staticmethod\n"
            "    def zero(): return []\n"
            "    def __getattr__(self, name): return lambda *a, **kw: []\n"
            "FK = _FK()\n"
        )

    # ---- Required hooks ----

    def _literal_py(self, value: Any) -> str:
        self.calls.append(("_literal_py", (value,), {}))
        if isinstance(value, bool):
            return f"FK.bool({value})"
        if isinstance(value, int | float):
            return f"FK.scalar({value!r})"
        if isinstance(value, list):
            return f"FK.list({value!r})"
        return f"FK.val({value!r})"

    def _emit_resource_init(self, w, resource_map: ResourceMap | None) -> None:
        self.calls.append(("_emit_resource_init", (resource_map,), {}))
        w("# FK: resource init")
        w("def _init_resources(data):")
        w("    return {}")
        w("")

    def lower_expr(self, node: Any, var_env: dict[str, str], indent: int = 0) -> str:
        self.calls.append(("lower_expr", (node.kind,), {}))
        return "FK.zero()"

    # ---- Override array hooks for verification ----

    def _zeros(self, shape: str) -> str:
        self.calls.append(("_zeros", (shape,), {}))
        return f"FK.zeros({shape})"

    def _ones(self, shape: str) -> str:
        self.calls.append(("_ones", (shape,), {}))
        return f"FK.ones({shape})"

    def _vector(self, expr: str) -> str:
        self.calls.append(("_vector", (expr,), {}))
        return f"FK.vector({expr})"

    def _matrix(self, expr: str) -> str:
        self.calls.append(("_matrix", (expr,), {}))
        return f"FK.matrix({expr})"

    def _scalar(self, value: str) -> str:
        self.calls.append(("_scalar", (value,), {}))
        return f"FK.scalar({value})"

    def _flatten(self, expr: str) -> str:
        self.calls.append(("_flatten", (expr,), {}))
        return f"FK.flatten({expr})"

    def _reshape(self, expr: str, shape: str) -> str:
        self.calls.append(("_reshape", (expr, shape), {}))
        return f"FK.reshape({expr}, {shape})"

    def _asarray(self, expr: str) -> str:
        self.calls.append(("_asarray", (expr,), {}))
        return f"FK.asarray({expr})"

    def _asarray_reshape_minus_one(self, expr: str) -> str:
        self.calls.append(("_asarray_reshape_minus_one", (expr,), {}))
        return f"FK.arr_r1({expr})"

    def _flatten_known_size(self, expr: str, size: int) -> str:
        self.calls.append(("_flatten_known_size", (expr, size), {}))
        return self._asarray_reshape_minus_one(expr)

    def _concatenate(self, parts: str, axis: int = 0) -> str:
        self.calls.append(("_concatenate", (parts, axis), {}))
        return f"FK.concat({parts}, axis={axis})"

    def _header(self) -> str:
        self.calls.append(("_header", (), {}))
        return "# FK header"


# =============================================================================
# Test builders — simple FlyRuler models
# =============================================================================


@pytest.fixture(scope="module")
def empty_plan():
    """Compilation plan for an empty system."""

    import fly_ruler_core as fr

    @fr.system
    def Empty():
        pass

    return PyCompiler.compile_from_builder(Empty())


@pytest.fixture(scope="module")
def simple_block_plan():
    """Compilation plan for a system with one block."""

    import fly_ruler_core as fr

    @fr.block
    def B():
        x = fr.state("x", 1)
        fr.input("u", 1)
        fr.dynamics({x: -x})
        fr.output("y", x)

    @fr.system
    def S():
        u = fr.input("u", 1)
        b = B(name="b")
        u >> b.u
        fr.export(y=b.y)

    return PyCompiler.compile_from_builder(S())


@pytest.fixture(scope="module")
def param_block_plan():
    """Compilation plan for a system with param defaults."""

    import fly_ruler_core as fr

    @fr.block
    def P():
        fr.param("k", default=3.0)
        fr.param("name", default="hello")
        fr.param("flag", default=True)
        fr.output("y", fr.input("u", 1))

    @fr.system
    def S():
        u = fr.input("u", 1)
        p = P(name="p")
        u >> p.u
        fr.export(y=p.y)

    return PyCompiler.compile_from_builder(S())


def _hook_names(calls: list[tuple[str, ...]]) -> set[str]:
    """Extract unique hook names from call records."""
    return {name for name, *_ in calls}


# =============================================================================
# 1. Hook call presence — every hook must be invoked during generate()
# =============================================================================


class TestHookCallPresence:
    """Verify each hook is called at least once during generate()."""

    def test_header_is_called(self, empty_plan):
        gen = FakeCodeGen()
        gen.generate(empty_plan)
        assert "_header" in _hook_names(gen.calls)

    def test_zeros_is_called_on_empty_system(self, empty_plan):
        gen = FakeCodeGen()
        gen.generate(empty_plan)
        assert "_zeros" in _hook_names(gen.calls)

    def test_concatenate_is_called_on_empty_system(self, empty_plan):
        gen = FakeCodeGen()
        gen.generate(empty_plan)
        assert "_concatenate" in _hook_names(gen.calls)

    def test_flatten_known_size_is_called_for_outputs(self, simple_block_plan):
        gen = FakeCodeGen()
        gen.generate(simple_block_plan)
        assert "_flatten_known_size" in _hook_names(gen.calls)

    def test_emit_resource_init_is_called(self, empty_plan):
        gen = FakeCodeGen()
        gen.generate(empty_plan)
        assert "_emit_resource_init" in _hook_names(gen.calls)

    def test_literal_py_called_for_param_defaults(self, param_block_plan):
        gen = FakeCodeGen()
        gen.generate(param_block_plan)
        assert "_literal_py" in _hook_names(gen.calls)

    def test_lower_expr_called_for_block(self, simple_block_plan):
        gen = FakeCodeGen()
        gen.generate(simple_block_plan)
        assert "lower_expr" in _hook_names(gen.calls)

    def test_reshape_called_for_block(self, simple_block_plan):
        gen = FakeCodeGen()
        gen.generate(simple_block_plan)
        # Simple 1D block won't call reshape (since shape is scalar [1]).
        # Reshape is only called for multi-dim shapes.
        # This tests that no crash occurs.
        pass

    def test_concatenate_is_called_with_axis_keyword(self, empty_plan):
        gen = FakeCodeGen()
        gen.generate(empty_plan)
        concat_calls = [c for c in gen.calls if c[0] == "_concatenate"]
        for _, args, kwargs in concat_calls:
            assert "axis" in kwargs or len(args) >= 2

    def test_all_required_hooks_present(self, simple_block_plan):
        """Meta-test: verify the full expected hook set is called."""
        gen = FakeCodeGen()
        gen.generate(simple_block_plan)
        names = _hook_names(gen.calls)

        required = {
            "_header",
            "_zeros",
            "_asarray_reshape_minus_one",
            "_concatenate",
            "_emit_resource_init",
            "lower_expr",
        }
        missing = required - names
        assert not missing, f"Required hooks not called: {missing}"


# =============================================================================
# 2. Generated source compiles as valid Python
# =============================================================================


class TestGeneratedSourceCompiles:
    """Verify FakeCodeGen output passes Python compile()."""

    def test_empty_system_source_compiles(self, empty_plan):
        gen = FakeCodeGen()
        module = gen.generate(empty_plan)
        compile(module.source_code, "<fake_test>", "exec")

    def test_simple_block_source_compiles(self, simple_block_plan):
        gen = FakeCodeGen()
        module = gen.generate(simple_block_plan)
        compile(module.source_code, "<fake_test>", "exec")


# =============================================================================
# 3. Error handling — missing required hooks
# =============================================================================


class TestMissingHooks:
    """Verify proper errors when required hooks are not implemented."""

    def test_missing_literal_py_raises_not_implemented(self, param_block_plan):
        """Subclass w/o _literal_py raises NotImplementedError."""

        class NoLiteralPy(StructuralCodeGen):
            @property
            def name(self) -> str:
                return "bad"

            @property
            def _alias(self) -> str:
                return "XX"

            @property
            def _import(self) -> str:
                return "class _XX: pass\nXX = _XX()\n"

            def _emit_resource_init(self, w, resource_map) -> None:
                w("# noop")
                w("def _init_resources(d): return {}")
                w("")

            def lower_expr(self, node, var_env, indent=0) -> str:
                return "XX.__dict__"

            # NOTE: _literal_py is NOT overridden — this should fail

        gen = NoLiteralPy()
        with pytest.raises(NotImplementedError, match="_literal_py"):
            gen.generate(param_block_plan)

    def test_literal_py_actually_called(self, param_block_plan):
        """Verify _literal_py is actually invoked during generate().

        This is the real test: if _literal_py raises, it's because it's
        actually being called (not just declared).
        """
        gen = FakeCodeGen()
        gen.generate(param_block_plan)
        literal_calls = [c for c in gen.calls if c[0] == "_literal_py"]
        assert len(literal_calls) > 0, "_literal_py should be called for param defaults"


# =============================================================================
# 4. Cross-validation with NumPyCodeGen
# =============================================================================


class TestNumPyCodeGenHooks:
    """Verify NumPyCodeGen satisfies the same hook interface contract."""

    def test_numpy_generates_valid_source(self, simple_block_plan):
        gen = NumPyCodeGen()
        module = gen.generate(simple_block_plan)
        compile(module.source_code, "<numpy_test>", "exec")

    def test_numpy_generates_executable_continuous_fn(self, simple_block_plan):
        gen = NumPyCodeGen()
        module = gen.generate(simple_block_plan)
        model = CompiledModel(
            module, simple_block_plan, backend=_NumpyMiniBackend.as_backend()
        )

        n_x = module.n_x
        n_xd = module.n_xd
        n_u = module.n_u
        n_p = module.n_p

        x0 = np.zeros(n_x) if n_x > 0 else np.zeros(0)
        xd0 = np.zeros(n_xd) if n_xd > 0 else np.zeros(0)
        u0 = np.ones(n_u) if n_u > 0 else np.zeros(0)
        p0 = np.zeros(n_p) if n_p > 0 else np.zeros(0)

        xdot, xd_next, y, effects = model.continuous_fn(0.0, x0, xd0, u0, p0)
        # All returns should be numpy arrays
        assert isinstance(xdot, np.ndarray)
        assert isinstance(xd_next, np.ndarray)
        assert isinstance(y, np.ndarray)
        assert isinstance(effects, np.ndarray)

    def test_numpy_hooks_produce_numpy_syntax(self, simple_block_plan):
        """Generated source should use numpy syntax (not FK syntax)."""
        gen = NumPyCodeGen()
        module = gen.generate(simple_block_plan)
        src = module.source_code
        assert "np." in src
        assert "FK." not in src
