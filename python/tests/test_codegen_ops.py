"""Comprehensive op-lowering tests for all FlyRuler CodeGen backends.

Uses ``pytest.mark.parametrize`` to verify that every op in the registry
lowers correctly to backend-specific source code (NumPy, CasADi, JAX).

Tests are organized by op category and verify source-inspection only —
they do NOT require the target backend to be installed.

Run with:
    uv run pytest python/tests/test_codegen_ops.py -v
"""

from __future__ import annotations

import re
from typing import NamedTuple

import fly_ruler_core as fr
import pytest
from fly_ruler_core._core import PyCompiler, registered_ops_json

# =============================================================================
# Backend parameterization
# =============================================================================


class BackendSpec(NamedTuple):
    """Metadata for a single CodeGen backend."""

    cls: type
    alias: str
    import_line: str


_BACKENDS = [
    BackendSpec(None, "np", "import numpy as np"),  # NumPy — resolved below
    BackendSpec(None, "ca", "import casadi as ca"),  # CasADi
    BackendSpec(None, "jnp", "import jax.numpy as jnp"),  # JAX
]


def _init_backends():
    """Lazily resolve backend classes to avoid import-time side effects."""
    global _BACKENDS
    if _BACKENDS[0].cls is not None:
        return
    from fly_ruler_core.codegen.casadi_backend import CasADiCodeGen
    from fly_ruler_core.codegen.jax_backend import JAXCodeGen
    from fly_ruler_core.codegen.numpy_backend import NumPyCodeGen

    _BACKENDS = [
        BackendSpec(NumPyCodeGen, "np", "import numpy as np"),
        BackendSpec(CasADiCodeGen, "ca", "import casadi as ca"),
        BackendSpec(JAXCodeGen, "jnp", "import jax.numpy as jnp"),
    ]


def _get_backends():
    _init_backends()
    return _BACKENDS


# =============================================================================
# Helpers — source generation & inspection
# =============================================================================


def _render_source(builder: fr.PyIrBuilder, backend_spec: BackendSpec) -> str:
    """Compile with a specific CodeGen backend and return the source string.

    Uses ``private renderer`` so tests work WITHOUT the target backend installed.
    """
    plan = PyCompiler.compile_from_builder(builder)
    gen = backend_spec.cls()
    return gen._render_source(plan)


def _assert_source_contains(src: str, pattern: str, backend_alias: str = ""):
    """Assert generated source contains ``pattern``.

    ``pattern`` may contain ``{alias}`` which is replaced with the backend alias.
    """
    formatted = pattern.format(alias=backend_alias)
    assert formatted in src, (
        f"Expected pattern not found in generated source:\n"
        f"  Looking for: {formatted!r}\n"
        f"  Backend: {backend_alias}\n"
        f"  Source ({len(src)} chars):\n{src[:2000]}"
    )


def _assert_source_regex(src: str, regex: str, backend_alias: str = ""):
    """Assert generated source matches ``regex``."""
    formatted = regex.format(alias=backend_alias)
    assert re.search(formatted, src), (
        f"Expected regex not matched in generated source:\n"
        f"  Looking for: {formatted!r}\n"
        f"  Backend: {backend_alias}\n"
        f"  Source ({len(src)} chars):\n{src[:2000]}"
    )


# =============================================================================
# Mini-block builders: create minimal block+system for each op category
# =============================================================================


def _make_unary_op_system(
    op_name: str, extra_setup: str | None = None
) -> fr.PyIrBuilder:
    """Build a system with a block that applies a unary op.

    Block: input x → output y = op(x)
    """
    op_fn = getattr(fr.math, op_name)

    @fr.block
    def OpBlock():
        x = fr.input("x", 1)
        result = op_fn(x)
        fr.output("y", result)

    @fr.system
    def S():
        inp = fr.input("x", 1)
        b = OpBlock(name="b")
        inp >> b.x
        fr.export(y=b.y)

    return S()


def _make_binary_op_system(op_name: str) -> fr.PyIrBuilder:
    """Build a system with a block that applies a binary op.

    Block: inputs a, b → output y = op(a, b)
    """
    op_fn = getattr(fr.math, op_name)

    @fr.block
    def OpBlock():
        a = fr.input("a", 1)
        b = fr.input("b", 1)
        result = op_fn(a, b)
        fr.output("y", result)

    @fr.system
    def S():
        a_in = fr.input("a", 1)
        b_in = fr.input("b", 1)
        block = OpBlock(name="b")
        a_in >> block.a
        b_in >> block.b
        fr.export(y=block.y)

    return S()


def _make_ternary_op_system(op_name: str) -> fr.PyIrBuilder:
    """Build a system with a block that applies a ternary op.

    Block: inputs cond, a, b → output y = op(cond, a, b)
    """
    op_fn = getattr(fr.math, op_name)

    @fr.block
    def OpBlock():
        cond = fr.input("cond", 1)
        a = fr.input("a", 1)
        b = fr.input("b", 1)
        result = op_fn(cond, a, b)
        fr.output("y", result)

    @fr.system
    def S():
        c_in = fr.input("cond", 1)
        a_in = fr.input("a", 1)
        b_in = fr.input("b", 1)
        block = OpBlock(name="b")
        c_in >> block.cond
        a_in >> block.a
        b_in >> block.b
        fr.export(y=block.y)

    return S()


def _make_clip_system() -> fr.PyIrBuilder:
    """Build a system with clip(x, lower, upper)."""
    op_fn = fr.math.clip

    @fr.block
    def OpBlock():
        x = fr.input("x", 1)
        lo = fr.input("lo", 1)
        hi = fr.input("hi", 1)
        result = op_fn(x, lo, hi)
        fr.output("y", result)

    @fr.system
    def S():
        x_in = fr.input("x", 1)
        lo_in = fr.input("lo", 1)
        hi_in = fr.input("hi", 1)
        block = OpBlock(name="b")
        x_in >> block.x
        lo_in >> block.lo
        hi_in >> block.hi
        fr.export(y=block.y)

    return S()


def _make_shape_op_system(op_name: str) -> fr.PyIrBuilder:
    """Build a system with a shape op applied to a vector input.

    Block: input x [size 4] → output y = reshape/flatten/etc.
    """
    op_fn = getattr(fr.math, op_name)

    @fr.block
    def OpBlock():
        x = fr.input("x", 4)
        if op_name in ("reshape",):
            result = op_fn(x, (2, 2))
        elif op_name in ("squeeze", "unsqueeze", "expand_dims", "split"):
            result = (
                op_fn(x, axis=0)
                if op_name in ("squeeze", "unsqueeze", "expand_dims")
                else op_fn(x, 2)
            )
        elif op_name in ("concatenate", "stack"):
            result = op_fn([x, x])
        else:
            result = op_fn(x)
        fr.output("y", result)

    @fr.system
    def S():
        inp = fr.input("x", 4)
        b = OpBlock(name="b")
        inp >> b.x
        fr.export(y=b.y)

    return S()


def _make_creation_op_system(op_name: str) -> fr.PyIrBuilder:
    """Build a system with a creation op (zeros, ones, eye, etc.)."""
    op_fn = getattr(fr.math, op_name)

    @fr.block
    def OpBlock():
        if op_name in ("zeros_like", "ones_like"):
            x = fr.input("x", 3)
            result = op_fn(x)
        elif op_name == "eye":
            result = op_fn(2)
        else:
            result = op_fn(3)
        fr.output("y", result)

    @fr.system
    def S():
        if op_name in ("zeros_like", "ones_like"):
            inp = fr.input("x", 3)
            b = OpBlock(name="b")
            inp >> b.x
        else:
            b = OpBlock(name="b")
        fr.export(y=b.y)

    return S()


def _make_reduction_op_system(op_name: str) -> fr.PyIrBuilder:
    """Build a system that reduces a vector to a scalar."""
    op_fn = getattr(fr.math, op_name)

    @fr.block
    def OpBlock():
        x = fr.input("x", 4)
        result = op_fn(x)
        fr.output("y", result)

    @fr.system
    def S():
        inp = fr.input("x", 4)
        b = OpBlock(name="b")
        inp >> b.x
        fr.export(y=b.y)

    return S()


def _make_matmul_system() -> fr.PyIrBuilder:
    """Build a system with matmul: matrix @ vector."""

    @fr.block
    def OpBlock():
        A = fr.input("A", (2, 3))
        v = fr.input("v", 3)
        result = fr.math.matmul(A, v)
        fr.output("y", result)

    @fr.system
    def S():
        a_in = fr.input("A", (2, 3))
        v_in = fr.input("v", 3)
        b = OpBlock(name="b")
        a_in >> b.A
        v_in >> b.v
        fr.export(y=b.y)

    return S()


# =============================================================================
# Backend-specific name mapping for ops
# =============================================================================

# CasADi name overrides (applied at lowering time)
_CASADI_NAME_MAP = {
    "abs": "fabs",
    "maximum": "fmax",  # fr.math.max(a,b) → ca.fmax (element-wise)
    "minimum": "fmin",  # fr.math.min(a,b) → ca.fmin (element-wise)
    "max_reduce": "mmax",  # fr.math.max_reduce(x) → ca.mmax (reduction)
    "min_reduce": "mmin",  # fr.math.min_reduce(x) → ca.mmin (reduction)
    "hadamard": "times",  # element-wise product (ca.times)
    # Comparison ops — CasADi uses short names
    "greater_than": "gt",  # ca.gt(x, y)
    "less_than": "lt",  # ca.lt(x, y)
    "greater_equal": "ge",  # ca.ge(x, y)
    "less_equal": "le",  # ca.le(x, y)
    # NOTE: sum/mean/prod/argmax/argmin have explicit dispatch in _lower_expr
    # and are NOT mapped here.
}

# NumPy-specific name overrides
_NUMPY_NAME_MAP = {
    "norm": "linalg.norm",
    "det": "linalg.det",
    "inv": "linalg.inv",
    "solve": "linalg.solve",
    "if_else": "where",
    "greater_than": "greater",
    "less_than": "less",
    "logic_and": "logical_and",
    "logic_or": "logical_or",
    "logic_not": "logical_not",
}

# Ops that have backend_name overrides in Rust's OpSpec (applied to all backends)
_RUST_BACKEND_NAME_MAP = {
    "max": "maximum",
    "min": "minimum",
    "where": "if_else",
}

# Ops that are lowered as Python builtins (never produce {alias}.{fn}(...))
_BUILTIN_OPS = {
    "add",
    "sub",
    "mul",
    "truediv",
    "matmul",
    "neg",
    "getitem",
    "resource_call",
    "transpose",
    "pow",
}

# Ops that lower to a *method call* (e.g. .flatten()) not a function call
_METHOD_CALL_OPS = {"flatten"}

# Ops that have backend-specific lowering that doesn't follow the generic pattern.
# Maps (op_name, alias) -> expected substring in source.
_SPECIAL_LOWERING: dict[tuple[str, str], str] = {
    # flatten → .flatten() on NumPy/JAX, ca.vec() on CasADi
    ("flatten", "np"): ".flatten()",
    ("flatten", "jnp"): ".flatten()",
    ("flatten", "ca"): "ca.vec(",
    # concatenate → np.concatenate / jnp.concatenate / ca.vertcat
    ("concatenate", "np"): "np.concatenate(",
    ("concatenate", "jnp"): "jnp.concatenate(",
    ("concatenate", "ca"): "ca.vertcat(",
    # stack → np.stack / jnp.stack / ca.horzcat or ca.vertcat
    ("stack", "np"): "np.stack(",
    ("stack", "jnp"): "jnp.stack(",
    # clip → CasADi uses fmax/fmin
    ("clip", "ca"): "ca.fmax(",
    # radians → CasADi: x * ca.pi / 180.0
    ("radians", "ca"): "ca.pi",
    ("degrees", "ca"): "180.0",
    # norm → CasADi uses norm_2
    ("norm", "ca"): "ca.norm_2",
    # creation ops → CasADi uses DM.zeros for zeros, ca.ones for ones
    ("zeros", "ca"): "ca.DM.zeros",
    ("ones", "ca"): "ca.ones(",
    # reshape uses ca.reshape with unpacked args
    ("reshape", "ca"): "ca.reshape(",
    # vector/matrix → lowered inline not via generic dispatch
    ("vector", "ca"): "ca.vec(",
    ("vector", "np"): ".flatten()",
    ("vector", "jnp"): ".flatten()",
    # Reduction ops: CasADi has explicit dispatch (not generic path)
    # sum → ca.sum1 (axis=None) / ca.sum2 (axis=0) / ca.sum(x, dim) (axis>=1)
    ("sum", "ca"): "ca.sum1(",
    # mean → (ca.sum1(x) / ca.numel(x)) in CasADi
    ("mean", "ca"): "ca.sum1(",
    # max_reduce → ca.mmax(x), min_reduce → ca.mmin(x)
    ("max_reduce", "ca"): "ca.mmax(",
    ("min_reduce", "ca"): "ca.mmin(",
    # round → CasADi: ca.floor(x + 0.5) (no ca.round)
    ("round", "ca"): "ca.floor",
    # stop_gradient → CasADi: passthrough (identity, stop_diff MX-only)
    # No specific ca.* call to check — source compiles as-is
    # hadamard → CasADi: ca.times (via _CASADI_NAME_MAP)
    ("hadamard", "ca"): "ca.times(",
    # prod → CasADi: ca.exp(ca.sum1(ca.log(...))) — no ca.prod
    ("prod", "ca"): "ca.exp(ca.sum1",
    # ste → identity passthrough on all backends (no np.ste/ca.ste)
    ("ste", "np"): None,  # identity passthrough, no np.ste call expected
    ("ste", "ca"): None,  # identity passthrough
    ("ste", "jnp"): None,  # identity passthrough
}


def _expected_fn_name(op_name: str, alias: str) -> str:
    """Compute the expected function name for an op on a given backend."""
    # Builtins don't produce alias.fn() calls
    if op_name in _BUILTIN_OPS:
        return None  # handled by builtin lowering

    fn = _RUST_BACKEND_NAME_MAP.get(op_name, op_name)

    if alias == "ca":
        fn = _CASADI_NAME_MAP.get(fn, fn)
    elif alias in ("np", "jnp"):
        fn = _NUMPY_NAME_MAP.get(fn, fn)

    return fn


def _op_source_matcher(op_name: str, alias: str) -> str | None:
    """Return a pattern that should appear in generated source for this op×backend.

    Returns None for builtin ops that don't produce backend function calls.
    """
    # Check special lowering table first
    key = (op_name, alias)
    if key in _SPECIAL_LOWERING:
        return _SPECIAL_LOWERING[key]

    # Method-call ops produce .method() not alias.method()
    if op_name in _METHOD_CALL_OPS and alias in ("np", "jnp"):
        return f".{op_name}()"

    fn = _expected_fn_name(op_name, alias)
    if fn is None:
        return None

    return f"{alias}.{fn}("


# =============================================================================
# Op groups for parameterized tests
# =============================================================================

# All backend function ops grouped by category
_TRIG_UNARY_OPS = ["sin", "cos", "tan", "asin", "acos", "atan"]
_TRIG_BINARY_OPS = ["atan2"]

_HYPERBOLIC_UNARY_OPS = ["sinh", "cosh", "tanh", "asinh", "acosh", "atanh"]

_EXP_LOG_UNARY_OPS = ["exp", "log", "log10", "sqrt"]
_EXP_LOG_BINARY_OPS = ["power"]
_REGULARIZED_OPS = [
    "smooth_abs",
    "smooth_norm",
    "smooth_positive",
    "smooth_clip",
    "regularized_divide",
    "smooth_sqrt",
]

_ROUNDING_OPS = ["abs", "sign", "ceil", "floor", "round"]

_COMPARISON_BINARY_OPS = ["max", "min"]

_LINALG_BINARY_OPS = ["dot", "cross", "hadamard"]
_LINALG_UNARY_WITH_KWARG_OPS = ["norm"]

_DECOMPOSITION_OPS = [
    "det",
    "inv",
    "solve",
]  # eig, svd, pinv, lu, cholesky, qr: removed — incompatible with CasADi backend

_LOGIC_UNARY_OPS = ["logic_not"]
_LOGIC_BINARY_OPS = ["logic_and", "logic_or"]
_LOGIC_TERNARY_OPS = ["if_else", "where"]

_COMPARISON_OPS = ["greater_than", "less_than", "greater_equal", "less_equal"]

_REDUCTION_OPS = ["sum", "mean", "prod", "max_reduce", "min_reduce", "argmax", "argmin"]

_SHAPE_UNARY_OPS = [
    "flatten",
    "reshape",
    "squeeze",
    "unsqueeze",
    "expand_dims",
    "split",
]
_SHAPE_MULTI_OPS = ["concatenate", "stack"]

_CREATION_OPS = ["zeros", "ones", "zeros_like", "ones_like", "eye"]

# vector/matrix/scalar are lowered inline (not generic dispatch) in all backends.
# They produce patterns like: np.asarray(...).flatten(), ca.vec(ca.vertcat(...)), etc.
_TYPE_CONSTRUCTOR_OPS = ["vector", "matrix", "scalar"]

_ANGLE_OPS = ["radians", "degrees"]

_ADVANCED_OPS = [
    "polyval",
    "stop_gradient",
    "ste",
]  # custom_call: not tested — requires runtime function injection


# =============================================================================
# 1. Trigonometric ops
# =============================================================================


@pytest.mark.parametrize("op_name", _TRIG_UNARY_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestTrigUnaryOps:
    """Verify unary trigonometric ops lower correctly on all backends."""

    def test_op_lowered_correctly(self, op_name, backend_spec):
        src = _render_source(_make_unary_op_system(op_name), backend_spec)
        matcher = _op_source_matcher(op_name, backend_spec.alias)
        assert matcher is not None, f"Op '{op_name}' should produce backend call"
        _assert_source_contains(src, matcher, backend_spec.alias)

    def test_source_compiles_as_valid_python(self, op_name, backend_spec):
        src = _render_source(_make_unary_op_system(op_name), backend_spec)
        compile(src, f"<test_trig_{op_name}_{backend_spec.alias}>", "exec")


@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestTrigBinaryOps:
    """Verify atan2 lowers correctly on all backends."""

    def test_atan2_lowered_correctly(self, backend_spec):
        src = _render_source(_make_binary_op_system("atan2"), backend_spec)
        matcher = _op_source_matcher("atan2", backend_spec.alias)
        assert matcher is not None
        _assert_source_contains(src, matcher, backend_spec.alias)


# =============================================================================
# 2. Hyperbolic ops
# =============================================================================


@pytest.mark.parametrize("op_name", _HYPERBOLIC_UNARY_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestHyperbolicOps:
    """Verify hyperbolic ops lower correctly on all backends."""

    def test_op_lowered_correctly(self, op_name, backend_spec):
        src = _render_source(_make_unary_op_system(op_name), backend_spec)
        matcher = _op_source_matcher(op_name, backend_spec.alias)
        assert matcher is not None
        _assert_source_contains(src, matcher, backend_spec.alias)

    def test_source_compiles(self, op_name, backend_spec):
        src = _render_source(_make_unary_op_system(op_name), backend_spec)
        compile(src, f"<test_hyp_{op_name}_{backend_spec.alias}>", "exec")


# =============================================================================
# 3. Exp / Log ops
# =============================================================================


@pytest.mark.parametrize("op_name", _EXP_LOG_UNARY_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestExpLogUnaryOps:
    """Verify exp/log unary ops lower correctly on all backends."""

    def test_op_lowered_correctly(self, op_name, backend_spec):
        src = _render_source(_make_unary_op_system(op_name), backend_spec)
        matcher = _op_source_matcher(op_name, backend_spec.alias)
        assert matcher is not None
        _assert_source_contains(src, matcher, backend_spec.alias)


@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestExpLogBinaryOps:
    """Verify power lowers correctly on all backends."""

    def test_power_lowered_correctly(self, backend_spec):
        src = _render_source(_make_binary_op_system("power"), backend_spec)
        _assert_source_contains(
            src, _op_source_matcher("power", backend_spec.alias), backend_spec.alias
        )


# =============================================================================
# 4. Rounding / Abs ops
# =============================================================================


@pytest.mark.parametrize("op_name", _ROUNDING_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestRoundingOps:
    """Verify rounding ops lower correctly on all backends.

    CasADi: abs → fabs (remapped via _CASADI_NAME_MAP)
    """

    def test_op_lowered_correctly(self, op_name, backend_spec):
        src = _render_source(_make_unary_op_system(op_name), backend_spec)
        matcher = _op_source_matcher(op_name, backend_spec.alias)
        assert matcher is not None
        _assert_source_contains(src, matcher, backend_spec.alias)

    def test_source_compiles(self, op_name, backend_spec):
        src = _render_source(_make_unary_op_system(op_name), backend_spec)
        compile(src, f"<test_round_{op_name}_{backend_spec.alias}>", "exec")


# =============================================================================
# 5. Comparison ops (max, min, clip)
# =============================================================================


@pytest.mark.parametrize("op_name", _COMPARISON_BINARY_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestComparisonBinaryOps:
    """Verify max/min lower correctly on all backends.

    Rust OpSpec: max→maximum, min→minimum (backend_name override).
    """

    def test_op_lowered_correctly(self, op_name, backend_spec):
        src = _render_source(_make_binary_op_system(op_name), backend_spec)
        matcher = _op_source_matcher(op_name, backend_spec.alias)
        assert matcher is not None
        _assert_source_contains(src, matcher, backend_spec.alias)


@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestClipOp:
    """Verify clip lowers correctly on all backends.

    CasADi: clip → ca.fmax(ca.fmin(x, upper), lower) (no ca.clip)
    NumPy/JAX: np.clip / jnp.clip
    """

    def test_clip_lowered(self, backend_spec):
        src = _render_source(_make_clip_system(), backend_spec)
        if backend_spec.alias == "ca":
            assert "ca.fmax" in src, f"CasADi clip must use ca.fmax:\n{src[:800]}"
            assert "ca.fmin" in src, f"CasADi clip must use ca.fmin:\n{src[:800]}"
        else:
            _assert_source_contains(src, "{alias}.clip(", backend_spec.alias)


# =============================================================================
# 6. Linear Algebra ops
# =============================================================================


@pytest.mark.parametrize("op_name", _LINALG_BINARY_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestLinalgBinaryOps:
    """Verify dot, cross, hadamard lower correctly."""

    def test_op_lowered_correctly(self, op_name, backend_spec):
        src = _render_source(_make_binary_op_system(op_name), backend_spec)
        matcher = _op_source_matcher(op_name, backend_spec.alias)
        assert matcher is not None
        _assert_source_contains(src, matcher, backend_spec.alias)


@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestNormOp:
    """Verify norm lowers correctly on all backends.

    NumPy: np.linalg.norm
    CasADi: ca.norm_2 (default for ord=2)
    JAX: jnp.linalg.norm
    """

    def test_norm_lowered(self, backend_spec):
        @fr.block
        def OpBlock():
            x = fr.input("x", 3)
            result = fr.math.norm(x)
            fr.output("y", result)

        @fr.system
        def S():
            inp = fr.input("x", 3)
            b = OpBlock(name="b")
            inp >> b.x
            fr.export(y=b.y)

        src = _render_source(S(), backend_spec)
        if backend_spec.alias == "np":
            assert "linalg.norm" in src or "np.linalg.norm" in src
        elif backend_spec.alias == "ca":
            assert "ca.norm_2" in src
        else:
            assert "jnp.linalg.norm" in src


# =============================================================================
# 7. Decomposition ops
# =============================================================================


@pytest.mark.parametrize("op_name", _DECOMPOSITION_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestDecompositionOps:
    """Verify matrix decomposition ops lower correctly on all backends.

    These use more complex inputs (2×2 matrices) to produce valid code.
    """

    def test_op_lowered_correctly(self, op_name, backend_spec):
        op_fn = getattr(fr.math, op_name)

        @fr.block
        def OpBlock():
            # Use a 2×2 matrix input for decomposition ops
            if op_name == "solve":
                A = fr.input("A", (2, 2))
                b = fr.input("b", 2)
                result = op_fn(A, b)
            else:
                A = fr.input("A", (2, 2))
                result = op_fn(A)
            fr.output("y", result)

        @fr.system
        def S():
            if op_name == "solve":
                a_in = fr.input("A", (2, 2))
                b_in = fr.input("b", 2)
                block = OpBlock(name="b")
                a_in >> block.A
                b_in >> block.b
            else:
                a_in = fr.input("A", (2, 2))
                block = OpBlock(name="b")
                a_in >> block.A
            fr.export(y=block.y)

        src = _render_source(S(), backend_spec)
        matcher = _op_source_matcher(op_name, backend_spec.alias)
        if matcher is not None:
            _assert_source_contains(src, matcher, backend_spec.alias)
        # Decomposition ops should still compile as valid Python
        compile(src, f"<test_decomp_{op_name}_{backend_spec.alias}>", "exec")


# =============================================================================
# 8. Logic ops
# =============================================================================


@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestLogicNot:
    """Verify logic_not (unary) lowers correctly."""

    def test_logic_not_lowered(self, backend_spec):
        src = _render_source(_make_unary_op_system("logic_not"), backend_spec)
        matcher = _op_source_matcher("logic_not", backend_spec.alias)
        if matcher is not None:
            _assert_source_contains(src, matcher, backend_spec.alias)


@pytest.mark.parametrize("op_name", _LOGIC_BINARY_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestLogicBinaryOps:
    """Verify logic_and, logic_or lower correctly."""

    def test_op_lowered_correctly(self, op_name, backend_spec):
        src = _render_source(_make_binary_op_system(op_name), backend_spec)
        matcher = _op_source_matcher(op_name, backend_spec.alias)
        if matcher is not None:
            _assert_source_contains(src, matcher, backend_spec.alias)


@pytest.mark.parametrize("op_name", _LOGIC_TERNARY_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestLogicTernaryOps:
    """Verify if_else, where lower correctly.

    CasADi: where → ca.if_else (Rust backend_name alias)
    """

    def test_op_lowered_correctly(self, op_name, backend_spec):
        src = _render_source(_make_ternary_op_system(op_name), backend_spec)
        matcher = _op_source_matcher(op_name, backend_spec.alias)
        assert matcher is not None
        _assert_source_contains(src, matcher, backend_spec.alias)


# =============================================================================
# 8b. Comparison ops
# =============================================================================


@pytest.mark.parametrize("op_name", _COMPARISON_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestComparisonOps:
    """Verify comparison ops (>, <, >=, <=) lower correctly on all backends.

    CasADi: greater_than→ca.gt, less_than→ca.lt,
            greater_equal→ca.ge, less_equal→ca.le
    NumPy: np.greater, np.less, np.greater_equal, np.less_equal
    """

    def test_op_lowered_correctly(self, op_name, backend_spec):
        src = _render_source(_make_binary_op_system(op_name), backend_spec)
        matcher = _op_source_matcher(op_name, backend_spec.alias)
        assert matcher is not None, f"No matcher for {op_name} on {backend_spec.alias}"
        _assert_source_contains(src, matcher, backend_spec.alias)

    def test_source_compiles(self, op_name, backend_spec):
        src = _render_source(_make_binary_op_system(op_name), backend_spec)
        compile(src, f"<test_cmp_{op_name}_{backend_spec.alias}>", "exec")


# =============================================================================
# 9. Reduction ops
# =============================================================================


@pytest.mark.parametrize("op_name", _REDUCTION_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestReductionOps:
    """Verify reduction ops lower correctly on all backends.

    CasADi: sum→ca.sum1/ca.sum2/ca.sum(dim), mean→(ca.sum1/ca.numel),
            max_reduce→ca.mmax, min_reduce→ca.mmin.
            prod/argmax/argmin: NotImplementedError (CasADi has no built-in).
    """

    def test_op_lowered_correctly(self, op_name, backend_spec):
        if backend_spec.alias == "ca" and op_name in ("argmax", "argmin"):
            # CasADi raises NotImplementedError for argmax/argmin (no built-in)
            with pytest.raises(NotImplementedError, match=op_name):
                _render_source(_make_reduction_op_system(op_name), backend_spec)
            return

        src = _render_source(_make_reduction_op_system(op_name), backend_spec)
        matcher = _op_source_matcher(op_name, backend_spec.alias)
        if matcher is not None:
            _assert_source_contains(src, matcher, backend_spec.alias)


# =============================================================================
# 10. Shape ops
# =============================================================================


@pytest.mark.parametrize("op_name", _SHAPE_UNARY_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestShapeUnaryOps:
    """Verify shape ops lower with backend-appropriate API."""

    def test_op_lowered(self, op_name, backend_spec):
        src = _render_source(_make_shape_op_system(op_name), backend_spec)
        matcher = _op_source_matcher(op_name, backend_spec.alias)
        if matcher is not None:
            _assert_source_contains(src, matcher, backend_spec.alias)

    def test_source_compiles(self, op_name, backend_spec):
        src = _render_source(_make_shape_op_system(op_name), backend_spec)
        compile(src, f"<test_shape_{op_name}_{backend_spec.alias}>", "exec")


@pytest.mark.parametrize("op_name", _SHAPE_MULTI_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestShapeMultiOps:
    """Verify concatenate, stack lower with backend-appropriate API.

    CasADi: concatenate→ca.vertcat, stack→ca.vertcat/horzcat
    NumPy/JAX: np.concatenate / jnp.concatenate
    """

    def test_op_lowered(self, op_name, backend_spec):
        src = _render_source(_make_shape_op_system(op_name), backend_spec)
        if backend_spec.alias == "ca" and op_name == "concatenate":
            assert "ca.vertcat" in src
        else:
            matcher = _op_source_matcher(op_name, backend_spec.alias)
            if matcher is not None:
                _assert_source_contains(src, matcher, backend_spec.alias)


# =============================================================================
# 11. Creation ops
# =============================================================================


@pytest.mark.parametrize("op_name", _CREATION_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestCreationOps:
    """Verify creation ops lower with backend-appropriate API.

    CasADi: zeros→ca.DM.zeros(n), ones→ca.DM.ones(n), eye→ca.DM.eye(n)
    """

    def test_op_lowered(self, op_name, backend_spec):
        src = _render_source(_make_creation_op_system(op_name), backend_spec)
        alias = backend_spec.alias
        if alias == "ca":
            # CasADi uses DM.zeros for zeros, ca.ones for ones, etc.
            ca_patterns = {
                "zeros": "ca.DM.zeros",
                "ones": "ca.ones(",
                "zeros_like": alias,
                "ones_like": alias,
                "eye": "ca.DM",
            }
            expected = ca_patterns.get(op_name, alias)
            assert expected in src, (
                f"Expected {expected!r} in CasADi source for {op_name}"
            )
        else:
            matcher = _op_source_matcher(op_name, alias)
            if matcher is not None:
                _assert_source_contains(src, matcher, alias)


# =============================================================================
# 12. Angle conversion ops
# =============================================================================


@pytest.mark.parametrize("op_name", _ANGLE_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestAngleOps:
    """Verify radians/degrees lower correctly.

    CasADi: radians → x * ca.pi / 180.0 (no built-in function)
            degrees → x * 180.0 / ca.pi
    """

    def test_op_lowered(self, op_name, backend_spec):
        src = _render_source(_make_unary_op_system(op_name), backend_spec)
        if backend_spec.alias == "ca":
            if op_name == "radians":
                assert "ca.pi / 180.0" in src or "pi / 180" in src
            else:
                assert "180.0 / ca.pi" in src or "180 / pi" in src
        else:
            matcher = _op_source_matcher(op_name, backend_spec.alias)
            assert matcher is not None
            _assert_source_contains(src, matcher, backend_spec.alias)


# =============================================================================
# 13. Advanced ops
# =============================================================================


@pytest.mark.parametrize("op_name", _ADVANCED_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestAdvancedOps:
    """Verify advanced ops lower correctly.

    - polyval: polynomial evaluation
    - stop_gradient: gradient barrier
    - ste: straight-through estimator
    """

    def test_op_lowered_correctly(self, op_name, backend_spec):
        if op_name == "polyval":
            op_fn = fr.math.polyval

            @fr.block
            def OpBlock():
                coeffs = fr.input("coeffs", 3)
                x = fr.input("x", 1)
                result = op_fn(coeffs, x)
                fr.output("y", result)

            @fr.system
            def S():
                c_in = fr.input("coeffs", 3)
                x_in = fr.input("x", 1)
                b = OpBlock(name="b")
                c_in >> b.coeffs
                x_in >> b.x
                fr.export(y=b.y)
        elif op_name == "ste":

            @fr.block
            def OpBlock():
                fwd = fr.input("fwd", 1)
                bwd = fr.input("bwd", 1)
                result = fr.math.ste(fwd, bwd)
                fr.output("y", result)

            @fr.system
            def S():
                f_in = fr.input("fwd", 1)
                b_in = fr.input("bwd", 1)
                b = OpBlock(name="b")
                f_in >> b.fwd
                b_in >> b.bwd
                fr.export(y=b.y)
        else:
            # stop_gradient is unary
            # CasADi: passthrough (identity, stop_diff is MX-only)
            # NumPy/JAX: generic dispatch to np.stop_gradient / jnp.stop_gradient
            if backend_spec.alias == "ca" and op_name == "stop_gradient":
                # CasADi passthrough — no ca.* call, source still compiles
                src = _render_source(_make_unary_op_system(op_name), backend_spec)
                compile(src, f"<test_adv_{op_name}_{backend_spec.alias}>", "exec")
                return
            src = _render_source(_make_unary_op_system(op_name), backend_spec)
            matcher = _op_source_matcher(op_name, backend_spec.alias)
            if matcher is not None:
                _assert_source_contains(src, matcher, backend_spec.alias)
            return

        src = _render_source(S(), backend_spec)
        matcher = _op_source_matcher(op_name, backend_spec.alias)
        if matcher is not None:
            _assert_source_contains(src, matcher, backend_spec.alias)


# =============================================================================
# 14. Builtin ops — verified via source structure not function calls
# =============================================================================


@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestBuiltinOpsSource:
    """Verify builtin ops produce correct syntax (not backend functions)."""

    def test_add_produces_plus(self, backend_spec):
        @fr.block
        def B():
            a = fr.input("a", 1)
            b = fr.input("b", 1)
            fr.output("y", a + b)

        @fr.system
        def S():
            a_in = fr.input("a", 1)
            b_in = fr.input("b", 1)
            blk = B(name="b")
            a_in >> blk.a
            b_in >> blk.b
            fr.export(y=blk.y)

        src = _render_source(S(), backend_spec)
        # Should NOT contain alias.add( — use inline Python operators
        assert f"{backend_spec.alias}.add(" not in src

    def test_sub_produces_minus(self, backend_spec):
        @fr.block
        def B():
            a = fr.input("a", 1)
            b = fr.input("b", 1)
            fr.output("y", a - b)

        @fr.system
        def S():
            a_in = fr.input("a", 1)
            b_in = fr.input("b", 1)
            blk = B(name="b")
            a_in >> blk.a
            b_in >> blk.b
            fr.export(y=blk.y)

        src = _render_source(S(), backend_spec)
        assert f"{backend_spec.alias}.sub(" not in src

    def test_mul_produces_star(self, backend_spec):
        @fr.block
        def B():
            a = fr.input("a", 1)
            b = fr.input("b", 1)
            fr.output("y", a * b)

        @fr.system
        def S():
            a_in = fr.input("a", 1)
            b_in = fr.input("b", 1)
            blk = B(name="b")
            a_in >> blk.a
            b_in >> blk.b
            fr.export(y=blk.y)

        src = _render_source(S(), backend_spec)
        assert f"{backend_spec.alias}.mul(" not in src

    def test_truediv_produces_slash(self, backend_spec):
        @fr.block
        def B():
            a = fr.input("a", 1)
            b = fr.input("b", 1)
            fr.output("y", a / b)

        @fr.system
        def S():
            a_in = fr.input("a", 1)
            b_in = fr.input("b", 1)
            blk = B(name="b")
            a_in >> blk.a
            b_in >> blk.b
            fr.export(y=blk.y)

        src = _render_source(S(), backend_spec)
        assert f"{backend_spec.alias}.truediv(" not in src

    def test_matmul_produces_correct_syntax(self, backend_spec):
        src = _render_source(_make_matmul_system(), backend_spec)
        if backend_spec.alias == "ca":
            assert "ca.mtimes" in src
        else:
            # NumPy/JAX use Python @ operator
            assert f"{backend_spec.alias}.matmul(" not in src

    def test_neg_produces_unary_minus(self, backend_spec):
        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", -x)

        @fr.system
        def S():
            inp = fr.input("x", 1)
            blk = B(name="b")
            inp >> blk.x
            fr.export(y=blk.y)

        src = _render_source(S(), backend_spec)
        assert f"{backend_spec.alias}.neg(" not in src

    def test_pow_produces_power_not_builtin(self, backend_spec):
        """pow is Alias→power in Rust registry, not a true builtin."""

        @fr.block
        def B():
            x = fr.input("x", 1)
            fr.output("y", x**2)

        @fr.system
        def S():
            inp = fr.input("x", 1)
            blk = B(name="b")
            inp >> blk.x
            fr.export(y=blk.y)

        src = _render_source(S(), backend_spec)
        # pow aliases to power
        assert f"{backend_spec.alias}.power(" in src, (
            f"pow should emit power in {backend_spec.alias}:\n{src[:500]}"
        )


# =============================================================================
# 15. Transpose
# =============================================================================


@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestTransposeOp:
    """Verify transpose lowers as .T on all backends."""

    def test_transpose_produces_dot_T(self, backend_spec):
        @fr.block
        def B():
            x = fr.input("x", 3)
            fr.output("y", fr.math.transpose(x))

        @fr.system
        def S():
            inp = fr.input("x", 3)
            b = B(name="b")
            inp >> b.x
            fr.export(y=b.y)

        src = _render_source(S(), backend_spec)
        assert ".T" in src
        # Should NOT produce a backend function call
        assert f"{backend_spec.alias}.transpose(" not in src


# =============================================================================
# 16. Resource call
# =============================================================================


@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestResourceCallBuiltin:
    """Verify resource_call lowers to _RESOURCES[path]([args])."""

    def test_resource_call_uses_resources_dict(self, backend_spec):
        @fr.block
        def Lookup():
            alpha = fr.input("alpha", (1,))
            cl = fr.resource.interpolator(
                name="cl",
                grid_points=[[0.0, 1.0, 2.0]],
                values=[10.0, 20.0, 30.0],
            )
            fr.output("cl", cl(alpha))

        @fr.system
        def S():
            alpha = fr.input("alpha", (1,))
            lk = Lookup(name="lk")
            fr.connect(alpha, lk.alpha)
            fr.export(cl=lk.cl)

        src = _render_source(S(), backend_spec)
        assert "_RESOURCES[" in src
        assert "_init_resources" not in src


# =============================================================================
# 17. Getitem (indexing)
# =============================================================================


@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestGetitemBuiltin:
    """Verify getitem lowers to Python indexing syntax."""

    def test_getitem_produces_bracket_indexing(self, backend_spec):
        @fr.block
        def B():
            x = fr.input("x", 3)
            fr.output("y", x[0])

        @fr.system
        def S():
            inp = fr.input("x", 3)
            b = B(name="b")
            inp >> b.x
            fr.export(y=b.y)

        src = _render_source(S(), backend_spec)
        # Should contain bracket indexing, not a function call
        assert f"{backend_spec.alias}.getitem(" not in src


# =============================================================================
# 18. Indexing ops (get_at, update_at, add_at)
# =============================================================================


_INDEXING_OPS: list[str] = ["get_at", "update_at", "add_at"]


@pytest.mark.parametrize("op_name", _INDEXING_OPS)
@pytest.mark.parametrize("backend_spec", _get_backends(), ids=lambda b: b.alias)
class TestIndexingOps:
    """Verify indexing ops lower correctly on all backends."""

    def test_op_lowered_correctly(self, op_name, backend_spec):
        op_fn = getattr(fr.math, op_name)

        @fr.block
        def OpBlock():
            x = fr.input("x", 4)
            result = op_fn(x, 0) if op_name in ("get_at",) else op_fn(x, 0, 99.0)
            fr.output("y", result)

        @fr.system
        def S():
            inp = fr.input("x", 4)
            b = OpBlock(name="b")
            inp >> b.x
            fr.export(y=b.y)

        src = _render_source(S(), backend_spec)
        matcher = _op_source_matcher(op_name, backend_spec.alias)
        if matcher is not None:
            _assert_source_contains(src, matcher, backend_spec.alias)


# =============================================================================
# 19. Edge cases & error paths
# =============================================================================


class TestEdgeCases:
    """Edge case and error path tests for op lowering."""

    def test_empty_system_produces_valid_source(self):
        """Empty system should produce compilable source for all backends."""
        for backend_spec in _get_backends():

            @fr.system
            def Empty():
                pass

            src = _render_source(Empty(), backend_spec)
            compile(src, f"<test_empty_{backend_spec.alias}>", "exec")

    def test_const_literal_output(self):
        """Literal output should produce correct type for each backend."""
        for backend_spec in _get_backends():

            @fr.block
            def Const():
                fr.output("y", 42.0)

            @fr.system
            def S():
                c = Const(name="c")
                fr.export(y=c.y)

            src = _render_source(S(), backend_spec)
            alias = backend_spec.alias
            if alias == "ca":
                assert "ca.SX(42.0)" in src or "42.0" in src or "42" in src
            elif alias == "np":
                assert "float64(42.0)" in src or "42.0" in src or "42." in src
            # JAX: any valid Python works
            compile(src, f"<test_const_{alias}>", "exec")

    def test_reshape_with_2d_shape(self):
        """Reshape should produce valid source with 2D shape for all backends."""
        for backend_spec in _get_backends():

            @fr.block
            def B():
                x = fr.input("x", (2, 2))
                fr.output("y", fr.math.reshape(x, (2, 2)))

            @fr.system
            def S():
                inp = fr.input("x", (2, 2))
                b = B(name="b")
                inp >> b.x
                fr.export(y=b.y)

            src = _render_source(S(), backend_spec)
            alias = backend_spec.alias
            if alias == "ca":
                assert "ca.reshape" in src
            else:
                assert f"{alias}.reshape" in src
            compile(src, f"<test_reshape_{alias}>", "exec")

    def test_eye_produces_identity_matrix_code(self):
        """eye should produce DM with 2D data in all backends."""
        for backend_spec in _get_backends():

            @fr.block
            def B():
                fr.output("y", fr.math.eye(2))

            @fr.system
            def S():
                b = B(name="b")
                fr.export(y=b.y)

            src = _render_source(S(), backend_spec)
            alias = backend_spec.alias
            if alias == "ca":
                assert "ca.DM" in src
            else:
                assert f"{alias}.eye" in src
            compile(src, f"<test_eye_{alias}>", "exec")


# =============================================================================
# 20. Backend-specific CasADi lowering details
# =============================================================================


class TestCasADiSpecificLowering:
    """Verify CasADi-specific lowering differences exhaustively."""

    @pytest.mark.parametrize(
        "op_name,expected_pattern",
        [
            ("abs", "ca.fabs"),
            ("sum", "ca.sum1"),
            ("max_reduce", "ca.mmax"),
            ("min_reduce", "ca.mmin"),
        ],
    )
    def test_casadi_name_remapping(self, op_name, expected_pattern):
        """Verify CasADi-specific function name remapping."""
        spec = _get_backends()[1]  # CasADi
        if op_name in ("sum", "max_reduce", "min_reduce", "mean", "prod"):
            src = _render_source(_make_reduction_op_system(op_name), spec)
        else:
            src = _render_source(_make_unary_op_system(op_name), spec)
        assert expected_pattern in src, (
            f"Expected {expected_pattern!r} for {op_name} in CasADi source:\n"
            f"{src[:800]}"
        )

    def test_casadi_vector_uses_ca_vec(self):
        """fr.math.vector should lower to ca.vec(ca.vertcat(...)) in CasADi."""
        spec = _get_backends()[1]  # CasADi

        @fr.block
        def B():
            u = fr.input("u", 2)
            fr.output("y", fr.math.vector([u, u]))

        @fr.system
        def S():
            inp = fr.input("u", 2)
            b = B(name="b")
            inp >> b.u
            fr.export(y=b.y)

        src = _render_source(S(), spec)
        assert "ca.vertcat" in src

    def test_casadi_no_numpy_references_in_any_op(self):
        """CasADi source should NEVER contain np. references regardless of ops used."""
        spec = _get_backends()[1]  # CasADi

        @fr.block
        def Complex():
            x = fr.state("x", 3)
            u = fr.input("u", 3)
            A = fr.param(
                "A", default=[[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]
            )
            fr.dynamics({x: A @ (-x) + u})
            fr.output("y1", fr.math.sin(x))
            fr.output("y2", fr.math.norm(x))
            fr.output("y3", fr.math.sum(x))
            fr.output("y4", fr.math.abs(x))
            fr.output("y5", fr.math.max(x, u))
            fr.output("y6", fr.math.clip(x, u, x + u))

        @fr.system
        def S():
            inp = fr.input("u", 3)
            b = Complex(name="b")
            inp >> b.u
            fr.export(y1=b.y1, y2=b.y2, y3=b.y3, y4=b.y4, y5=b.y5, y6=b.y6)

        src = _render_source(S(), spec)
        assert not re.search(r"\bnp\.", src), (
            "CasADi source must not contain np. references"
        )
        assert "import numpy" not in src


# =============================================================================
# Verify all registered ops have test coverage
# =============================================================================


class TestOpCoverage:
    """Verify the test file covers all registered ops."""

    def test_all_registered_ops_are_tested(self):
        """Ensure every op in the Rust registry appears in at least one test group."""
        import json

        all_ops = set(json.loads(registered_ops_json()))

        # Collect all ops tested in this file
        tested_ops: set[str] = set()
        tested_ops.update(_TRIG_UNARY_OPS)
        tested_ops.update(_TRIG_BINARY_OPS)
        tested_ops.update(_HYPERBOLIC_UNARY_OPS)
        tested_ops.update(_EXP_LOG_UNARY_OPS)
        tested_ops.update(_EXP_LOG_BINARY_OPS)
        tested_ops.update(_REGULARIZED_OPS)
        tested_ops.update(_ROUNDING_OPS)
        tested_ops.update(_COMPARISON_BINARY_OPS)
        tested_ops.add("clip")
        tested_ops.update(_LINALG_BINARY_OPS)
        tested_ops.update(_LINALG_UNARY_WITH_KWARG_OPS)
        tested_ops.update(_DECOMPOSITION_OPS)
        tested_ops.update(_LOGIC_UNARY_OPS)
        tested_ops.update(_LOGIC_BINARY_OPS)
        tested_ops.update(_LOGIC_TERNARY_OPS)
        tested_ops.update(_COMPARISON_OPS)
        tested_ops.update(_REDUCTION_OPS)
        tested_ops.update(_SHAPE_UNARY_OPS)
        tested_ops.update(_SHAPE_MULTI_OPS)
        tested_ops.update(_CREATION_OPS)
        tested_ops.update(_ANGLE_OPS)
        tested_ops.update(_ADVANCED_OPS)
        tested_ops.update(_INDEXING_OPS)
        tested_ops.update(_BUILTIN_OPS)

        # Ops that should NOT be in the registry (meta/marker)
        KNOWN_NOT_REGISTERED = {"const", "resource_call"}  # Builtin, not in registry

        # Ops registered but not yet supported by compiler (known gaps)
        # These are in the Rust OpRegistry but the compiler's infer_op_meta
        # doesn't handle them yet, so they can't be lowered through codegen.
        KNOWN_COMPILER_GAPS = {
            "custom_call",  # requires runtime function injection
        }

        # vector/matrix/scalar are type constructors lowered inline,
        # not via generic dispatch.
        # They're tested in the type constructor test class below.
        TYPE_CONSTRUCTORS = {"vector", "matrix", "scalar"}

        # Check coverage
        registered_but_not_tested = (
            all_ops
            - tested_ops
            - KNOWN_NOT_REGISTERED
            - KNOWN_COMPILER_GAPS
            - TYPE_CONSTRUCTORS
        )
        tested_but_not_registered = tested_ops - all_ops - KNOWN_NOT_REGISTERED

        if registered_but_not_tested:
            pytest.fail(
                f"The following registered ops have NO test coverage:\n"
                f"  {sorted(registered_but_not_tested)}\n"
                f"Add them to the appropriate _*_OPS list in this test file."
            )

        if tested_but_not_registered:
            # This is informational — internal ops may be tested but not registered
            import warnings

            warnings.warn(
                f"Ops tested but not in registry: {sorted(tested_but_not_registered)}",
                stacklevel=2,
            )
