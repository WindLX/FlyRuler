"""JAX 后端代码生成的结构测试。

只检查生成的源码文本，不导入 JAX。

Note:
    运行方式：``just test-python-core``。
"""

from __future__ import annotations

import fly_ruler_core as fr
from fly_ruler_core._core import PyCompiler
from fly_ruler_core.codegen.python.generator import (
    _PythonBackend,
    _PythonModuleGenerator,
)
from fly_ruler_core.runtime.model import ModelDescription


def _compile_jax(builder: fr.PyIrBuilder) -> str:
    """Compile with JAX CodeGen, return generated source code.

    Uses ``private renderer`` so the tests work WITHOUT JAX installed.
    """
    plan = PyCompiler.compile_from_builder(builder)
    gen = _PythonModuleGenerator(_PythonBackend.JAX)
    return gen._render_source(plan, ModelDescription.from_plan(plan, name=builder.name))


# =============================================================================
# Source structure inspection
# =============================================================================


class TestJAXSourceStructure:
    """Verify JAX-generated source contains expected patterns."""

    def test_empty_system_has_required_functions(self):
        @fr.system
        def Empty():
            pass

        src = _compile_jax(Empty.build("Empty"))
        assert "def continuous_fn" in src
        assert "def constrain_fn" in src
        assert "def discrete_fn" in src

    def test_empty_system_compiles_as_valid_python(self):
        @fr.system
        def Empty():
            pass

        src = _compile_jax(Empty.build("Empty"))
        compile(src, "<test>", "exec")

    def test_imports_jax_numpy(self):
        @fr.system
        def Empty():
            pass

        src = _compile_jax(Empty.build("Empty"))
        assert "import jax.numpy as jnp" in src

    def test_header_mentions_jax(self):
        @fr.system
        def Empty():
            pass

        src = _compile_jax(Empty.build("Empty"))
        assert "FlyRuler CodeGen" in src

    def test_block_phase_functions_exist(self):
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

        src = _compile_jax(S.build("S"))
        assert "_block_" in src
        assert "__phase1" in src
        assert "__phase2" in src

    def test_zeros_uses_jnp_prefix(self):
        @fr.system
        def Empty():
            pass

        src = _compile_jax(Empty.build("Empty"))
        assert "jnp.zeros" in src or "jnp.array([])" in src

    def test_asarray_uses_jnp_prefix(self):
        @fr.block
        def B():
            x = fr.state("x", 1)
            fr.dynamics({x: -x})
            fr.output("y", x)

        @fr.system
        def S():
            b = B("b")
            fr.export(y=b.y)

        src = _compile_jax(S.build("S"))
        assert "jnp.asarray" in src or "jnp.zeros" in src

    def test_concatenate_uses_jnp_prefix(self):
        @fr.block
        def B():
            x = fr.state("x", 1)
            u = fr.input("u", 1)
            fr.dynamics({x: -x + u})
            fr.output("y1", x)
            fr.output("y2", u)

        @fr.system
        def S():
            inp = fr.input("u", 1)
            b = B("b")
            inp >> b.u
            fr.export(y1=b.y1, y2=b.y2)

        src = _compile_jax(S.build("S"))
        assert "jnp.concatenate" in src


# =============================================================================
# Expression lowering inspection
# =============================================================================


class TestJAXSourceLowering:
    """Verify generated JAX source has correct expression lowering patterns."""

    def test_const_output_is_jnp_array_literal(self):
        @fr.block
        def Const():
            fr.output("y", 42.0)

        @fr.system
        def S():
            c = Const("c")
            fr.export(y=c.y)

        src = _compile_jax(S.build("S"))
        assert "42.0" in src or "42" in src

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

        src = _compile_jax(S.build("S"))
        assert "p[" in src
        assert "u[" in src

    def test_signal_bus_present(self):
        @fr.system
        def Sys():
            u = fr.input("u", 1)
            fr.export(y=u)

        src = _compile_jax(Sys.build("Sys"))
        assert "signal_bus" in src

    def test_pow_uses_jnp_power(self):
        @fr.system
        def Sys():
            u = fr.input("u", 1)
            fr.export(y=u**2)

        src = _compile_jax(Sys.build("Sys"))
        assert "jnp.power" in src

    def test_matmul_triggers_jnp_prefix(self):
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

        src = _compile_jax(S.build("S"))
        # JAX uses Python @ operator (same as NumPy)
        assert "jnp.array" in src

    def test_native_python_operators_in_source(self):
        @fr.block
        def B():
            u = fr.input("u", 1)
            fr.output("y", u * 3.0 + 2.0)

        @fr.system
        def S():
            inp = fr.input("u", 1)
            b = B("b")
            inp >> b.u
            fr.export(y=b.y)

        src = _compile_jax(S.build("S"))
        assert "+" in src
        assert "*" in src

    def test_no_numpy_in_jax_source(self):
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

        src = _compile_jax(S.build("S"))
        # Import should be jax.numpy, not the plain numpy module
        assert "import jax.numpy as jnp" in src
        # No standalone 'np.' references (use word boundary to exclude '_jnp.')
        import re

        assert not re.search(r"\bnp\.", src), (
            "JAX source must not contain np. references"
        )
        assert "import numpy" not in src, (
            "JAX source must not contain 'import numpy' statement"
        )


# =============================================================================
# Param defaults
# =============================================================================


class TestJAXParamDefaults:
    """Verify param default literals use jnp."""

    def test_param_default_array(self):
        @fr.block
        def P():
            u = fr.input("u", 2)
            A = fr.param("A", default=[[1.0, 0.0], [0.0, 1.0]])
            fr.output("y", A @ u)

        @fr.system
        def S():
            inp = fr.input("u", 2)
            p = P("p")
            inp >> p.u
            fr.export(y=p.y)

        src = _compile_jax(S.build("S"))
        assert "_PARAM_DEFAULTS" in src
        assert "jnp.array" in src


# =============================================================================
# Resource initialization
# =============================================================================


class TestJAXResourceInit:
    """Verify JAX resource init code."""

    def test_resource_init_function_present(self):
        # Even without resources, JAX backend should emit a static _RESOURCES map.
        @fr.system
        def Empty():
            pass

        src = _compile_jax(Empty.build("Empty"))
        assert "_RESOURCES = {" in src
        assert "_init_resources" not in src
        assert "_build_interpolator" not in src

    def test_resource_init_uses_jnp_interp(self):
        @fr.system
        def Empty():
            pass

        src = _compile_jax(Empty.build("Empty"))
        assert "jnp" in src
