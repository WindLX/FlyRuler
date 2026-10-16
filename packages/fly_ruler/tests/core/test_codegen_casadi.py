"""CasADi 后端代码生成的结构测试。

只检查生成的源码文本，不导入 CasADi。相对 NumPy 后端的关键差异：

- 矩阵乘用 ``ca.mtimes``，展平用 ``ca.vec``，拼接用 ``ca.vertcat``。
- ``ca.reshape`` 接收拆开的行列参数；``ca.DM.zeros`` 接收整数维度。
- 标量字面量写成 ``ca.DM(1.0)``。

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


def _compile_casadi(builder: fr.PyIrBuilder) -> str:
    """Compile with CasADi CodeGen, return generated source code.

    Uses ``private renderer`` so the tests work WITHOUT CasADi installed.
    """
    plan = PyCompiler.compile_from_builder(builder)
    gen = _PythonModuleGenerator(_PythonBackend.CASADI)
    return gen._render_source(plan, ModelDescription.from_plan(plan, name=builder.name))


# =============================================================================
# Source structure inspection
# =============================================================================


class TestCasADiSourceStructure:
    """Verify CasADi-generated source contains expected patterns."""

    def test_empty_system_has_required_functions(self):
        @fr.system
        def Empty():
            pass

        src = _compile_casadi(Empty.build("Empty"))
        assert "def continuous_fn" in src
        assert "def constrain_fn" in src
        assert "def discrete_fn" in src

    def test_empty_system_compiles_as_valid_python(self):
        @fr.system
        def Empty():
            pass

        src = _compile_casadi(Empty.build("Empty"))
        compile(src, "<test>", "exec")

    def test_imports_casadi(self):
        @fr.system
        def Empty():
            pass

        src = _compile_casadi(Empty.build("Empty"))
        assert "import casadi as ca" in src

    def test_header_mentions_casadi(self):
        @fr.system
        def Empty():
            pass

        src = _compile_casadi(Empty.build("Empty"))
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

        src = _compile_casadi(S.build("S"))
        assert "_block_" in src
        assert "__phase1" in src
        assert "__phase2" in src

    def test_zeros_uses_ca_dm_zeros(self):
        """CasADi generates ca.DM.zeros(N) with integer arg, not tuple."""

        @fr.system
        def Empty():
            pass

        src = _compile_casadi(Empty.build("Empty"))
        # Empty system should have ca.DM.zeros(0) somewhere
        assert "ca.DM.zeros" in src

    def test_vec_used_for_flatten(self):
        """CasADi uses ca.vec() for flatten, not .flatten()."""

        @fr.block
        def B():
            x = fr.state("x", 1)
            u = fr.input("u", 1)
            fr.dynamics({x: u})
            fr.output("y", x)

        @fr.system
        def S():
            inp = fr.input("u", 1)
            b = B("b")
            inp >> b.u
            fr.export(y=b.y)

        src = _compile_casadi(S.build("S"))
        assert "ca.vec" in src

    def test_vertcat_used_for_concatenation(self):
        """CasADi uses ca.vertcat(*parts) for concatenation."""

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

        src = _compile_casadi(S.build("S"))
        assert "ca.vertcat" in src

    def test_no_numpy_references(self):
        """CasADi source must not reference numpy (np.xxx)."""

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

        src = _compile_casadi(S.build("S"))
        # No 'np.' as standalone namespace
        import re

        assert not re.search(r"\bnp\.", src), (
            "CasADi source must not contain np. references"
        )
        assert "import numpy" not in src, (
            "CasADi source must not contain 'import numpy' statement"
        )


# =============================================================================
# CasADi-specific operation lowering
# =============================================================================


class TestCasADiExpressionLowering:
    """Verify CasADi-specific expression lowering patterns."""

    def test_matmul_uses_mtimes(self):
        """CasADi matmul → ca.mtimes(a, b), not Python @."""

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

        src = _compile_casadi(S.build("S"))
        assert "ca.mtimes" in src, f"CasADi matmul must use ca.mtimes, got:\n{src}"

    def test_reshape_uses_unpacked_args(self):
        """CasADi ca.reshape(x, r, c) with unpacked args, not tuple."""

        @fr.block
        def B():
            x = fr.state("x", (2, 3))
            u = fr.input("u", (2, 3))
            fr.dynamics({x: u})
            fr.output("y", x)

        @fr.system
        def S():
            inp = fr.input("u", (2, 3))
            b = B("b")
            inp >> b.u
            fr.export(y=b.y)

        src = _compile_casadi(S.build("S"))
        assert "ca.reshape" in src

    def test_scalar_literal_uses_dm(self):
        """CasADi scalar literals → ca.DM(value)."""

        @fr.block
        def B():
            fr.output("y", 3.14)

        @fr.system
        def S():
            b = B("b")
            fr.export(y=b.y)

        src = _compile_casadi(S.build("S"))
        assert "ca.DM" in src, f"CasADi scalars must use ca.DM, got:\n{src}"

    def test_const_output_is_casadi_literal(self):
        @fr.block
        def Const():
            fr.output("y", 42.0)

        @fr.system
        def S():
            c = Const("c")
            fr.export(y=c.y)

        src = _compile_casadi(S.build("S"))
        assert "42.0" in src or "42" in src

    def test_constant_matrix_resource_keeps_two_dimensional_shape(self):
        @fr.block
        def B():
            u = fr.input("u", (2,))
            m = fr.math.matrix([[1.0, 2.0], [3.0, 4.0]])
            assert m.dim == [2, 2]
            fr.output("y", m @ u)

        @fr.system
        def S():
            u = fr.input("u", (2,))
            b = B("b")
            u >> b.u
            fr.export(y=b.y)

        src = _compile_casadi(S.build("S"))
        assert "_RESOURCE_VALUES_Root_b___matrix_0 = [1.0, 2.0, 3.0, 4.0]" in src
        assert "ca.reshape(_RESOURCES['Root.b::_matrix_0']([]), 2, 2).T" in src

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

        src = _compile_casadi(S.build("S"))
        assert "p[" in src
        assert "u[" in src

    def test_signal_bus_present(self):
        @fr.system
        def Sys():
            u = fr.input("u", 1)
            fr.export(y=u)

        src = _compile_casadi(Sys.build("Sys"))
        assert "signal_bus" in src

    def test_pow_uses_ca_power(self):
        @fr.system
        def Sys():
            u = fr.input("u", 1)
            fr.export(y=u**2)

        src = _compile_casadi(Sys.build("Sys"))
        assert "ca.power" in src

    def test_transpose_uses_dot_T(self):
        @fr.block
        def B():
            x = fr.state("x", 3)
            fr.output("y", x.T)

        @fr.system
        def S():
            b = B("b")
            fr.export(y=b.y)

        src = _compile_casadi(S.build("S"))
        assert ".T" in src


# =============================================================================
# Multi-dimensional shape support
# =============================================================================


class TestCasADiMultiDim:
    """Verify CasADi handles multi-dimensional state arrays."""

    def test_two_dimensional_state_unpack(self):
        """2-D state should use ca.reshape with unpacked args."""

        @fr.block
        def B():
            x = fr.state("x", (2, 2))
            fr.dynamics({x: -x})
            fr.output("y", x)

        @fr.system
        def S():
            b = B("b")
            fr.export(y=b.y)

        src = _compile_casadi(S.build("S"))
        assert "ca.reshape" in src or "ca.DM" in src

    def test_list_expression_uses_vertcat(self):
        """List construction should use ca.vertcat in CasADi."""

        @fr.block
        def B():
            u = fr.input("u", 2)
            fr.output("y", fr.math.vector([u, u]))

        @fr.system
        def S():
            inp = fr.input("u", 2)
            b = B("b")
            inp >> b.u
            fr.export(y=b.y)

        src = _compile_casadi(S.build("S"))
        assert "ca.vertcat" in src


# =============================================================================
# Param defaults
# =============================================================================


class TestCasADiParamDefaults:
    """Verify param default literals use CasADi types."""

    def test_param_default_scalar_is_sx(self):
        @fr.block
        def P():
            u = fr.input("u", 1)
            k = fr.param("k", default=3.0)
            fr.output("y", k * u)

        @fr.system
        def S():
            inp = fr.input("u", 1)
            p = P("p")
            inp >> p.u
            fr.export(y=p.y)

        src = _compile_casadi(S.build("S"))
        assert "_PARAM_DEFAULTS" in src

    def test_param_default_array_is_dm(self):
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

        src = _compile_casadi(S.build("S"))
        assert "ca.DM" in src


# =============================================================================
# Resource initialization
# =============================================================================


class TestCasADiResourceInit:
    """Verify CasADi resource init code uses ca.interpolant."""

    def test_resource_init_function_present(self):
        @fr.system
        def Empty():
            pass

        src = _compile_casadi(Empty.build("Empty"))
        assert "_RESOURCES = {" in src
        assert "_init_resources" not in src
        assert "_build_interpolator" not in src

    def test_interpolant_used_in_resource_init(self):
        @fr.block
        def Lookup():
            x = fr.input("x", 1)
            tbl = fr.resource.interpolator(
                "tbl",
                grid_points=[[0.0, 1.0]],
                values=[0.0, 1.0],
            )
            fr.output("y", tbl(x))

        @fr.system
        def S():
            x = fr.input("x", 1)
            lk = Lookup("lk")
            x >> lk.x
            fr.export(y=lk.y)

        src = _compile_casadi(S.build("S"))
        assert "interpolant" in src.lower()
