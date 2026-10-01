"""
TDD API Compliance Test Suite
==============================

Comprehensive tests evaluating the FlyRuler Python DSL API against the
IDEAL_API_DESIGN.md and API_SEMANTICS_AUDIT.md specifications.

Categories
----------
1. Port Declaration     — input / state / dstate / param / output
2. Block Semantics      — dynamics / next_step / constrain / effects
3. Connections          — connect() / >> operator
4. System Declaration   — export() / system inputs / empty boundary
5. Subsystem            — nested @fr.system
6. Error Paths          — dim mismatch / missing params / ragged sequences
7. Runtime Execution    — continuous_fn / discrete_fn / constrain_fn / effects
8. Resource             — fr.resource.interpolator()
9. Integration          — spring-mass / multi-block / MIMO

Markers
-------
- ``@pytest.mark.xfail`` — known gaps or bugs; fix in subsequent phases.
"""

from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core.api.resource_namespace import resource as _resource_ns

# ============================================================================
# Shared test infrastructure
# ============================================================================


class _NumpyMiniBackend:
    """Minimal NumPy backend for compilation tests."""

    @staticmethod
    def asarray(data: Any) -> np.ndarray:
        return np.asarray(data)

    @staticmethod
    def scalar(value: float) -> np.ndarray:
        return np.asarray([value], dtype=float)

    @staticmethod
    def vector(data: Any) -> np.ndarray:
        return np.asarray(data, dtype=float).flatten()

    @staticmethod
    def matrix(data: Any) -> np.ndarray:
        return np.asarray(data, dtype=float)

    @staticmethod
    def array(data: Any, shape: tuple[int, ...]) -> np.ndarray:
        value = np.asarray(data, dtype=float)
        expected_size = int(np.prod(shape))
        if value.size != expected_size:
            raise ValueError(
                f"expected {expected_size} values for shape {shape}, got {value.size}"
            )
        return value.reshape(shape)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> np.ndarray:
        return np.zeros(shape)

    @staticmethod
    def zeros_like(x: Any) -> np.ndarray:
        return np.zeros_like(x)

    @staticmethod
    def ones(shape: tuple[int, ...]) -> np.ndarray:
        return np.ones(shape)

    @staticmethod
    def ones_like(x: Any) -> np.ndarray:
        return np.ones_like(x)

    @staticmethod
    def eye(n: int) -> np.ndarray:
        return np.eye(n)

    @staticmethod
    def reshape(x: Any, shape: tuple[int, ...]) -> np.ndarray:
        return np.reshape(x, shape)

    @staticmethod
    def slice(x: np.ndarray, start: int, stop: int) -> np.ndarray:
        return x[start:stop]

    @staticmethod
    def size(x: np.ndarray) -> int:
        return int(x.size)

    @staticmethod
    def concatenate(arrays: list[np.ndarray], axis: int = 0) -> np.ndarray:
        return np.concatenate(arrays, axis=axis)

    @staticmethod
    def stack(arrays: list[np.ndarray], axis: int = 0) -> np.ndarray:
        return np.stack(arrays, axis=axis)

    @staticmethod
    def flatten(x: Any) -> np.ndarray:
        return np.asarray(x).flatten()

    @staticmethod
    def split(
        x: Any, indices_or_sections: int | list[int], axis: int = 0
    ) -> list[np.ndarray]:
        return np.split(x, indices_or_sections, axis=axis)

    @staticmethod
    def squeeze(x: Any, axis: int | None = None) -> np.ndarray:
        return np.squeeze(x, axis=axis)

    @staticmethod
    def unsqueeze(x: Any, axis: int) -> np.ndarray:
        return np.expand_dims(x, axis)

    @staticmethod
    def expand_dims(x: Any, axis: int) -> np.ndarray:
        return np.expand_dims(x, axis)

    @classmethod
    def as_backend(cls) -> fr.Backend[Any]:

        return fr.Backend(
            name="numpy_mini",
            codegen_factory=lambda: None,  # type: ignore[return-value]
            runtime_factory=lambda: cls,
        )

    @staticmethod
    def clip(x: Any, lower: Any, upper: Any) -> np.ndarray:
        return np.clip(x, lower, upper)

    # ---- 数学函数 (MathBackend 协议要求) ----
    @staticmethod
    def norm(x: Any, ord: int | float = 2) -> np.ndarray:
        result = np.linalg.norm(x, ord=ord)
        return np.asarray([result], dtype=float) if result.ndim == 0 else result

    @staticmethod
    def dot(a: Any, b: Any) -> np.ndarray:
        result = np.dot(np.asarray(a).flatten(), np.asarray(b).flatten())
        return np.asarray([result], dtype=float)

    @staticmethod
    def cross(a: Any, b: Any) -> np.ndarray:
        return np.cross(np.asarray(a).flatten(), np.asarray(b).flatten())

    @staticmethod
    def sqrt(x: Any) -> np.ndarray:
        return np.sqrt(np.asarray(x, dtype=float))

    @staticmethod
    def sin(x: Any) -> np.ndarray:
        return np.sin(np.asarray(x, dtype=float))

    @staticmethod
    def cos(x: Any) -> np.ndarray:
        return np.cos(np.asarray(x, dtype=float))

    @staticmethod
    def tan(x: Any) -> np.ndarray:
        return np.tan(np.asarray(x, dtype=float))

    @staticmethod
    def exp(x: Any) -> np.ndarray:
        return np.exp(np.asarray(x, dtype=float))

    @staticmethod
    def log(x: Any) -> np.ndarray:
        return np.log(np.asarray(x, dtype=float))

    @staticmethod
    def abs(x: Any) -> np.ndarray:
        return np.abs(np.asarray(x, dtype=float))

    @staticmethod
    def sign(x: Any) -> np.ndarray:
        return np.sign(np.asarray(x, dtype=float))

    @staticmethod
    def sum(x: Any, axis: int | None = None) -> np.ndarray:
        s = np.sum(np.asarray(x, dtype=float), axis=axis)
        return np.asarray([s], dtype=float) if s.ndim == 0 else s

    @staticmethod
    def mean(x: Any, axis: int | None = None) -> np.ndarray:
        m = np.mean(np.asarray(x, dtype=float), axis=axis)
        return np.asarray([m], dtype=float) if m.ndim == 0 else m

    @staticmethod
    def max(x: Any, y: Any) -> np.ndarray:
        return np.maximum(np.asarray(x, dtype=float), np.asarray(y, dtype=float))

    @staticmethod
    def min(x: Any, y: Any) -> np.ndarray:
        return np.minimum(np.asarray(x, dtype=float), np.asarray(y, dtype=float))

    @staticmethod
    def max_reduce(x: Any, axis: int | None = None) -> np.ndarray:
        m = np.max(np.asarray(x, dtype=float), axis=axis)
        return np.asarray([m], dtype=float) if m.ndim == 0 else m

    @staticmethod
    def min_reduce(x: Any, axis: int | None = None) -> np.ndarray:
        m = np.min(np.asarray(x, dtype=float), axis=axis)
        return np.asarray([m], dtype=float) if m.ndim == 0 else m

    @staticmethod
    def power(x: Any, y: Any) -> np.ndarray:
        return np.power(np.asarray(x, dtype=float), np.asarray(y, dtype=float))

    @staticmethod
    def transpose(x: Any) -> np.ndarray:
        return np.asarray(x, dtype=float).T

    @staticmethod
    def sinh(x: Any) -> np.ndarray:
        return np.sinh(np.asarray(x, dtype=float))

    @staticmethod
    def cosh(x: Any) -> np.ndarray:
        return np.cosh(np.asarray(x, dtype=float))

    @staticmethod
    def tanh(x: Any) -> np.ndarray:
        return np.tanh(np.asarray(x, dtype=float))

    @staticmethod
    def asin(x: Any) -> np.ndarray:
        return np.arcsin(np.asarray(x, dtype=float))

    @staticmethod
    def acos(x: Any) -> np.ndarray:
        return np.arccos(np.asarray(x, dtype=float))

    @staticmethod
    def atan(x: Any) -> np.ndarray:
        return np.arctan(np.asarray(x, dtype=float))

    @staticmethod
    def atan2(x: Any, y: Any) -> np.ndarray:
        return np.arctan2(np.asarray(x, dtype=float), np.asarray(y, dtype=float))

    @staticmethod
    def ceil(x: Any) -> np.ndarray:
        return np.ceil(np.asarray(x, dtype=float))

    @staticmethod
    def floor(x: Any) -> np.ndarray:
        return np.floor(np.asarray(x, dtype=float))

    @staticmethod
    def degrees(x: Any) -> np.ndarray:
        return np.degrees(np.asarray(x, dtype=float))

    @staticmethod
    def radians(x: Any) -> np.ndarray:
        return np.radians(np.asarray(x, dtype=float))

    @staticmethod
    def log10(x: Any) -> np.ndarray:
        return np.log10(np.asarray(x, dtype=float))

    @staticmethod
    def asinh(x: Any) -> np.ndarray:
        return np.arcsinh(np.asarray(x, dtype=float))

    @staticmethod
    def acosh(x: Any) -> np.ndarray:
        return np.arccosh(np.asarray(x, dtype=float))

    @staticmethod
    def atanh(x: Any) -> np.ndarray:
        return np.arctanh(np.asarray(x, dtype=float))

    @staticmethod
    def prod(x: Any, axis: int | None = None) -> np.ndarray:
        p = np.prod(np.asarray(x, dtype=float), axis=axis)
        return np.asarray([p], dtype=float) if p.ndim == 0 else p

    @staticmethod
    def argmax(x: Any, axis: int | None = None) -> np.ndarray:
        return np.argmax(np.asarray(x, dtype=float), axis=axis)

    @staticmethod
    def argmin(x: Any, axis: int | None = None) -> np.ndarray:
        return np.argmin(np.asarray(x, dtype=float), axis=axis)

    @staticmethod
    def hadamard(a: Any, b: Any) -> np.ndarray:
        return np.multiply(np.asarray(a, dtype=float), np.asarray(b, dtype=float))

    @staticmethod
    def matmul(a: Any, b: Any) -> np.ndarray:
        return np.asarray(a, dtype=float) @ np.asarray(b, dtype=float)

    @staticmethod
    def det(x: Any) -> np.ndarray:
        d = np.linalg.det(np.asarray(x, dtype=float))
        return np.asarray([d], dtype=float)

    @staticmethod
    def inv(x: Any) -> np.ndarray:
        return np.linalg.inv(np.asarray(x, dtype=float))

    @staticmethod
    def solve(a: Any, b: Any) -> np.ndarray:
        return np.linalg.solve(np.asarray(a, dtype=float), np.asarray(b, dtype=float))

    @staticmethod
    def pinv(x: Any) -> np.ndarray:
        return np.linalg.pinv(np.asarray(x, dtype=float))

    @staticmethod
    def cholesky(x: Any) -> np.ndarray:
        return np.linalg.cholesky(np.asarray(x, dtype=float))

    @staticmethod
    def eig(x: Any) -> tuple[np.ndarray, np.ndarray]:
        w, v = np.linalg.eig(np.asarray(x, dtype=float))
        return w, v

    @staticmethod
    def svd(x: Any) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        return np.linalg.svd(np.asarray(x, dtype=float))

    @staticmethod
    def qr(x: Any) -> tuple[np.ndarray, np.ndarray]:
        return np.linalg.qr(np.asarray(x, dtype=float))

    @staticmethod
    def lu(x: Any) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        from scipy.linalg import lu as _lu

        p, l_mat, u_mat = _lu(np.asarray(x, dtype=float))
        return p, l_mat, u_mat

    @staticmethod
    def round(x: Any) -> np.ndarray:
        return np.round(np.asarray(x, dtype=float))

    @staticmethod
    def get_at(x: Any, indices: Any) -> np.ndarray:
        return np.asarray(x, dtype=float)[indices]

    @staticmethod
    def update_at(x: Any, indices: Any, values: Any) -> np.ndarray:
        arr = np.asarray(x, dtype=float).copy()
        arr[indices] = np.asarray(values, dtype=float)
        return arr

    @staticmethod
    def add_at(x: Any, indices: Any, values: Any) -> np.ndarray:
        arr = np.asarray(x, dtype=float).copy()
        arr[indices] += np.asarray(values, dtype=float)
        return arr

    @staticmethod
    def if_else(condition: Any, if_true: Any, if_false: Any) -> np.ndarray:
        return np.where(
            np.asarray(condition, dtype=bool),
            np.asarray(if_true, dtype=float),
            np.asarray(if_false, dtype=float),
        )

    @staticmethod
    def logic_and(x: Any, y: Any) -> np.ndarray:
        return np.logical_and(x, y)

    @staticmethod
    def logic_or(x: Any, y: Any) -> np.ndarray:
        return np.logical_or(x, y)

    @staticmethod
    def logic_not(x: Any) -> np.ndarray:
        return np.logical_not(x)

    @staticmethod
    def polyval(coeffs: Any, x: Any) -> np.ndarray:
        return np.polyval(np.asarray(coeffs), np.asarray(x, dtype=float))

    @staticmethod
    def ste(forward_value: Any, backward_value: Any) -> np.ndarray:
        return np.asarray(forward_value, dtype=float)

    @staticmethod
    def stop_gradient(x: Any) -> np.ndarray:
        return np.asarray(x, dtype=float)

    @staticmethod
    def custom_call(
        func: Any,
        args: list[np.ndarray],
        kwargs: dict[str, Any] | None = None,
        name: str | None = None,
    ) -> list[np.ndarray]:
        return list(func(*args, **(kwargs or {})))

    @staticmethod
    def create_interpolator(
        grid_points: list[np.ndarray],
        values: np.ndarray,
        method: str = "linear",
        n_out: int | None = None,
        name: str | None = None,
    ) -> Any:
        gp = np.asarray(grid_points[0], dtype=float)
        vals = np.asarray(values, dtype=float)

        def _fn(coords: list[Any]) -> np.ndarray:
            coord = float(np.asarray(coords[0]).reshape(-1)[0])
            return np.asarray([np.interp(coord, gp, vals)], dtype=float)

        return _fn


def _compile(
    builder: fr.PyIrBuilder, backend: type = _NumpyMiniBackend
) -> fr.CompiledModel[Any]:
    return fr.Compiler(fr.CompilerSpec(dt=0.01)).compile(builder)


# ----- Schema helpers -----


def _assert_port(
    ports: dict | list,
    name: str,
    dim: list[int] | None = None,
    dtype: str | None = None,
) -> dict:
    """
    Assert a port exists in a port container (dict or list) with expected dim/dtype.
    """
    if isinstance(ports, dict):
        assert name in ports, f"port '{name}' not found in {list(ports.keys())}"
        port = ports[name]
    else:
        port = None
        for p in ports:
            if p.get("name") == name:
                port = p
                break
        assert port is not None, (
            f"port '{name}' not found in {[p.get('name') for p in ports]}"
        )

    if dim is not None:
        actual_dim = port.get("dim")
        assert actual_dim == dim, f"{name}.dim: expected {dim}, got {actual_dim}"
    if dtype is not None:
        assert port["dtype"] == dtype, (
            f"{name}.dtype: expected {dtype}, got {port['dtype']}"
        )
    return port


# ============================================================================
# Category 1: Port Declaration Tests
# ============================================================================


class TestPortDeclaration:
    """Test dim/dtype inference for all port declaration functions."""

    # ---- input ----

    def test_input_basic_dim(self) -> None:
        @fr.block
        def B():
            u = fr.input("u", (3,))
            fr.output("u_out", u)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(schema["blocks"]["Root.b"]["inputs"], "u", dim=[3], dtype="Float")

    def test_input_with_dtype(self) -> None:
        @fr.block
        def B():
            cmd = fr.input("cmd", (4,), dtype="Bool")
            fr.output("cmd_out", cmd)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(schema["blocks"]["Root.b"]["inputs"], "cmd", dim=[4], dtype="Bool")

    def test_input_in_system_scope(self) -> None:
        @fr.system
        def S():
            fr.input("ref", (3,))
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(schema["system_inputs"], "ref", dim=[3], dtype="Float")

    def test_input_normalizes_bare_int(self) -> None:
        """An int dim should be normalized to a 1-element tuple."""

        @fr.block
        def B():
            u = fr.input("u", 3)
            fr.output("u_out", u)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(schema["blocks"]["Root.b"]["inputs"], "u", dim=[3], dtype="Float")

    # ---- state ----

    def test_state_basic_dim(self) -> None:
        @fr.block
        def B():
            x = fr.state("x", (3,))
            fr.output("x_out", x)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(schema["blocks"]["Root.b"]["states"], "x", dim=[3], dtype="Float")

    def test_state_normalizes_bare_int(self) -> None:
        @fr.block
        def B():
            x = fr.state("x", 5)
            fr.output("x_out", x)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(schema["blocks"]["Root.b"]["states"], "x", dim=[5], dtype="Float")

    def test_state_default_manifold_is_euclidean(self) -> None:
        @fr.block
        def B():
            x = fr.state("x", (3,))
            fr.output("x_out", x)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        port = _assert_port(schema["blocks"]["Root.b"]["states"], "x")
        assert port["manifold"] == "Euclidean"

    def test_state_so3_manifold(self) -> None:
        @fr.block
        def B():
            q = fr.state("q", (4,), manifold="SO3")
            fr.output("q_out", q)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        port = _assert_port(schema["blocks"]["Root.b"]["states"], "q")
        assert port["manifold"] == "SO3"
        assert port["representation"] == "Quaternion"

    def test_state_so3_rotation_matrix_representation(self) -> None:
        @fr.block
        def B():
            rotation_matrix = fr.state("rotation_matrix", (3, 3), manifold="SO3")
            fr.output("rotation_matrix_out", rotation_matrix)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        port = _assert_port(schema["blocks"]["Root.b"]["states"], "rotation_matrix")
        assert port["manifold"] == "SO3"
        assert port["representation"] == "RotationMatrix"

    @pytest.mark.parametrize("dim", [(3,), (9,), (2, 2), (3, 4)])
    def test_state_so3_rejects_invalid_storage(self, dim: tuple[int, ...]) -> None:
        @fr.block
        def B():
            rotation = fr.state("rotation", dim, manifold="SO3")
            fr.dynamics({rotation: fr.math.vector([0.0, 0.0, 0.0])})

        @fr.system
        def S():
            B(name="b")
            fr.export()

        with pytest.raises(ValueError, match="unit-quaternion|rotation-matrix"):
            fr.Compiler(fr.CompilerSpec()).compile(S())

    # ---- dstate ----

    def test_dstate_basic_dim(self) -> None:
        @fr.block
        def B():
            d = fr.dstate("counter", (1,))
            fr.output("d_out", d)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(
            schema["blocks"]["Root.b"]["discrete_states"],
            "counter",
            dim=[1],
            dtype="Float",
        )

    def test_dstate_normalizes_bare_int(self) -> None:
        @fr.block
        def B():
            d = fr.dstate("mem", 2)
            fr.output("d_out", d)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(
            schema["blocks"]["Root.b"]["discrete_states"], "mem", dim=[2], dtype="Float"
        )

    # ---- param ----

    def test_param_dim_from_scalar_default(self) -> None:
        @fr.block
        def B():
            p = fr.param("k", default=2.0)
            fr.output("p_out", p)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(schema["blocks"]["Root.b"]["params"], "k", dim=[1], dtype="Float")

    def test_param_dim_from_vector_default(self) -> None:
        @fr.block
        def B():
            p = fr.param("gains", default=[1.0, 2.0, 3.0])
            fr.output("p_out", p)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(
            schema["blocks"]["Root.b"]["params"], "gains", dim=[3], dtype="Float"
        )

    def test_param_dim_from_matrix_default(self) -> None:
        @fr.block
        def B():
            p = fr.param("M", default=[[1.0, 0.0], [0.0, 1.0]])
            fr.output("p_out", p)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(
            schema["blocks"]["Root.b"]["params"], "M", dim=[2, 2], dtype="Float"
        )

    def test_param_dim_from_ndarray_default(self) -> None:
        @fr.block
        def B():
            p = fr.param("arr", default=np.array([10.0, 20.0, 30.0]))
            fr.output("p_out", p)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(
            schema["blocks"]["Root.b"]["params"], "arr", dim=[3], dtype="Float"
        )

    def test_param_explicit_dim_overrides_inference(self) -> None:
        @fr.block
        def B():
            p = fr.param("vec", dim=(5,), default=[1.0, 2.0, 3.0])
            fr.output("p_out", p)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(
            schema["blocks"]["Root.b"]["params"], "vec", dim=[5], dtype="Float"
        )

    def test_param_requires_dim_or_default(self) -> None:
        @fr.block
        def B():
            fr.param("missing")

        @fr.system
        def S():
            B(name="b")
            fr.export()

        with pytest.raises(TypeError, match="requires either dim or default"):
            S(name="Root")

    # ---- output ----

    def test_output_infers_from_signal_ref(self) -> None:
        @fr.block
        def B():
            u = fr.input("u", (3,))
            fr.output("y", u)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(schema["blocks"]["Root.b"]["outputs"], "y", dim=[3], dtype="Float")

    def test_output_infers_from_expression(self) -> None:
        @fr.block
        def B():
            u = fr.input("u", (3,))
            fr.output("shifted", u + 1.0)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(
            schema["blocks"]["Root.b"]["outputs"], "shifted", dim=[3], dtype="Float"
        )

    def test_output_infers_from_scalar(self) -> None:
        @fr.block
        def B():
            fr.output("bias", 0.5)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        # NOTE: current impl returns (1,) for scalars; IDEAL spec says ()
        _assert_port(
            schema["blocks"]["Root.b"]["outputs"], "bias", dim=[1], dtype="Float"
        )

    def test_output_infers_from_list(self) -> None:
        @fr.block
        def B():
            fr.output("vec", [1.0, 2.0, 3.0])

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(
            schema["blocks"]["Root.b"]["outputs"], "vec", dim=[3], dtype="Float"
        )

    def test_output_infers_from_ndarray(self) -> None:
        @fr.block
        def B():
            fr.output("mat", np.eye(2))

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(
            schema["blocks"]["Root.b"]["outputs"], "mat", dim=[2, 2], dtype="Float"
        )

    def test_output_infers_bool_dtype(self) -> None:
        @fr.block
        def B():
            fr.output("flag", True)

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(
            schema["blocks"]["Root.b"]["outputs"], "flag", dim=[1], dtype="Bool"
        )

    def test_output_explicit_dim_override(self) -> None:
        @fr.block
        def B():
            u = fr.input("u", (3,))
            fr.output("forced", u, dim=(2,), dtype="Bool")

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(
            schema["blocks"]["Root.b"]["outputs"], "forced", dim=[2], dtype="Bool"
        )

    def test_output_explicit_dtype_override(self) -> None:
        @fr.block
        def B():
            u = fr.input("u", (3,))
            fr.output("as_bool", u, dtype="Bool")

        @fr.system
        def S():
            B(name="b")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(
            schema["blocks"]["Root.b"]["outputs"], "as_bool", dim=[3], dtype="Bool"
        )


# ============================================================================
# Category 2: Block Semantic Declaration Tests
# ============================================================================


class TestBlockSemantics:
    """Test dynamics, next_step, constrain, and effects declarations."""

    # ---- dynamics ----

    def test_dynamics_single_state_linear(self) -> None:
        @fr.block
        def Integrator():
            x = fr.state("x", (1,))
            u = fr.input("u", (1,))
            fr.output("y", x)
            fr.dynamics({x: u})

        @fr.system
        def S():
            u = fr.input("u", (1,))
            b = Integrator(name="plant")
            fr.connect(u, b.u)
            fr.export(y=b.y)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([3.0])})
        xdot, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build({"x": np.array([5.0])}),
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.xdot.read(xdot)["x"], np.array([3.0]))
        np.testing.assert_allclose(model.y.read(y_flat)["y"], np.array([5.0]))

    def test_dynamics_multi_state_spring_mass(self) -> None:
        @fr.block
        def SpringMass():
            x = fr.state("x", (1,))
            xv = fr.state("xv", (1,))
            f = fr.input("f", (1,))
            m = fr.param("m", default=1.0)
            k = fr.param("k", default=1.0)
            c = fr.param("c", default=0.1)
            fr.output("pos", x)
            fr.output("vel", xv)
            fr.dynamics({x: xv, xv: (f - c * xv - k * x) / m})

        @fr.system
        def S():
            f = fr.input("f", (1,))
            sm = SpringMass(name="plant")
            fr.connect(f, sm.f)
            fr.export(pos_out=sm.pos, vel_out=sm.vel)

        model = _compile(S(name="spring_mass"))
        u_flat = model.u.build({"f": np.array([0.0])})
        x_flat = model.x.build({"x": np.array([1.0]), "xv": np.array([0.0])})
        p_flat = model.p.build(
            {"m": np.array([2.0]), "k": np.array([10.0]), "c": np.array([1.0])}
        )

        xdot, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            x_flat,
            model.xd.build(),
            u_flat,
            p_flat,
        )
        xdot_g = model.xdot.read(xdot)
        np.testing.assert_allclose(xdot_g["x"], np.array([0.0]))  # dx/dt = xv = 0
        np.testing.assert_allclose(
            xdot_g["xv"], np.array([-5.0])
        )  # (0 - 0 - 10)/2 = -5

    def test_dynamics_with_param_value(self) -> None:
        @fr.block
        def GainInt():
            x = fr.state("x", (1,))
            u = fr.input("u", (1,))
            gain = fr.param("gain", default=2.0)
            fr.output("y", x)
            fr.dynamics({x: gain * u})

        @fr.system
        def S():
            u = fr.input("u", (1,))
            b = GainInt(name="plant")
            fr.connect(u, b.u)
            fr.export(y=b.y)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([4.0])})
        xdot, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build({"x": np.array([7.0])}),
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.xdot.read(xdot)["x"], np.array([8.0]))
        np.testing.assert_allclose(model.y.read(y_flat)["y"], np.array([7.0]))

    # ---- next_step ----

    def test_next_step_single_discrete_state(self) -> None:
        @fr.block
        def Counter():
            xd = fr.dstate("count", (1,))
            inc = fr.input("inc", (1,))
            fr.output("out", xd)
            fr.next_step({xd: xd + inc})

        @fr.system
        def S():
            u = fr.input("u", (1,))
            b = Counter(name="counter")
            fr.connect(u, b.inc)
            fr.export(y=b.out)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([1.0])})
        xd_flat = model.xd.build({"count": np.array([5.0])})

        _, xd_next, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            xd_flat,
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.xd.read(xd_next)["count"], np.array([6.0]))
        np.testing.assert_allclose(model.y.read(y_flat)["y"], np.array([5.0]))

    def test_next_step_multi_discrete_state(self) -> None:
        @fr.block
        def DualCounter():
            a = fr.dstate("a", (1,))
            b = fr.dstate("b", (1,))
            fr.output("sum", a + b)
            fr.next_step({a: a + 1.0, b: b + 2.0})

        @fr.system
        def S():
            dc = DualCounter(name="dc")
            fr.export(sum=dc.sum)

        model = _compile(S(name="sys"))
        xd_flat = model.xd.build({"a": np.array([0.0]), "b": np.array([10.0])})

        _, xd_next, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            xd_flat,
            model.u.build(),
            model.p.build(),
        )
        np.testing.assert_allclose(model.xd.read(xd_next)["a"], np.array([1.0]))
        np.testing.assert_allclose(model.xd.read(xd_next)["b"], np.array([12.0]))
        np.testing.assert_allclose(model.y.read(y_flat)["sum"], np.array([10.0]))

    # ---- constrain ----

    def test_constrain_norm_preserving(self) -> None:
        @fr.block
        def NormBlock():
            q = fr.state("q", (2,))
            fr.output("q_out", q)
            fr.dynamics({q: fr.math.vector([0.1, 0.2])})
            fr.constrain({q: q / fr.math.norm(q)})

        @fr.system
        def S():
            NormBlock(name="nb")
            fr.export()

        model = _compile(S(name="sys"))
        x_flat = model.x.build({"q": np.array([3.0, 4.0])})

        x, xd, y, effects = model.discrete_fn(
            np.array([0.0]),
            x_flat,
            model.xd.build(),
            model.u.build(),
            model.p.build(),
        )
        q_next = model.x.read(x)["q"]
        np.testing.assert_allclose(np.linalg.norm(q_next), 1.0, atol=1e-10)

    def test_constrain_applied_after_integration(self) -> None:
        @fr.block
        def ClampBlock():
            x = fr.state("x", (1,))
            fr.output("x_out", x)
            fr.dynamics({x: fr.math.scalar(100.0)})
            fr.constrain({x: x * 0.0})

        @fr.system
        def S():
            ClampBlock(name="cb")
            fr.export()

        model = _compile(S(name="sys"))
        x_flat = model.x.build({"x": np.array([1.0])})

        x, xd, y, effects = model.discrete_fn(
            np.array([0.0]),
            x_flat,
            model.xd.build(),
            model.u.build(),
            model.p.build(),
        )
        np.testing.assert_allclose(model.x.read(x)["x"], np.array([0.0]))

    # ---- effects ----

    def test_effects_single(self) -> None:
        @fr.block
        def Energy():
            x = fr.state("x", (1,))
            fr.output("x_out", x)
            fr.dynamics({x: fr.math.scalar(0.0)})
            fr.effects(x_squared=x * x)

        @fr.system
        def S():
            Energy(name="e")
            fr.export()

        model = _compile(S(name="sys"))
        x_flat = model.x.build({"x": np.array([3.0])})

        _, _, _, effects_flat = model.continuous_fn(
            np.array([0.0]),
            x_flat,
            model.xd.build(),
            model.u.build(),
            model.p.build(),
        )
        effects = model.effects.read(effects_flat, by="path")
        effect_path = [k for k in model.effects.keys if "x_squared" in k][0]
        np.testing.assert_allclose(effects[effect_path], np.array([9.0]))

    def test_effects_multiple(self) -> None:
        @fr.block
        def MultiEffects():
            v = fr.state("v", (1,))
            m = fr.param("m", default=1.0)
            fr.output("v_out", v)
            fr.dynamics({v: fr.math.scalar(0.0)})
            fr.effects(ke=0.5 * m * v * v, speed=v)

        @fr.system
        def S():
            MultiEffects(name="me")
            fr.export()

        model = _compile(S(name="sys"))
        x_flat = model.x.build({"v": np.array([10.0])})
        p_flat = model.p.build({"m": np.array([2.0])})

        _, _, _, effects_flat = model.continuous_fn(
            np.array([0.0]),
            x_flat,
            model.xd.build(),
            model.u.build(),
            p_flat,
        )
        effects = model.effects.read(effects_flat, by="path")
        ke_path = [k for k in model.effects.keys if "ke" in k][0]
        speed_path = [k for k in model.effects.keys if "speed" in k][0]
        np.testing.assert_allclose(effects[ke_path], np.array([100.0]))
        np.testing.assert_allclose(effects[speed_path], np.array([10.0]))

    # ---- combined ----

    def test_combined_dynamics_and_effects(self) -> None:
        @fr.block
        def Combined():
            x = fr.state("x", (1,))
            u = fr.input("u", (1,))
            fr.output("y", x)
            fr.dynamics({x: u})
            fr.effects(energy=x * x)

        @fr.system
        def S():
            u = fr.input("u", (1,))
            b = Combined(name="cb")
            fr.connect(u, b.u)
            fr.export(y=b.y)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([2.0])})
        x_flat = model.x.build({"x": np.array([3.0])})

        xdot, _, y_flat, effects_flat = model.continuous_fn(
            np.array([0.0]),
            x_flat,
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.xdot.read(xdot)["x"], np.array([2.0]))
        np.testing.assert_allclose(model.y.read(y_flat)["y"], np.array([3.0]))
        energy_path = [k for k in model.effects.keys if "energy" in k][0]
        np.testing.assert_allclose(
            model.effects.read(effects_flat, by="path")[energy_path], np.array([9.0])
        )

    def test_combined_continuous_and_discrete_states(self) -> None:
        @fr.block
        def Hybrid():
            x = fr.state("x", (1,))
            d = fr.dstate("d", (1,))
            u = fr.input("u", (1,))
            fr.output("x_out", x)
            fr.output("d_out", d)
            fr.dynamics({x: u})
            fr.next_step({d: d + x})

        @fr.system
        def S():
            u = fr.input("u", (1,))
            b = Hybrid(name="hybrid")
            fr.connect(u, b.u)
            fr.export(x_out=b.x_out, d_out=b.d_out)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([1.0])})
        x_flat = model.x.build({"x": np.array([10.0])})
        xd_flat = model.xd.build({"d": np.array([100.0])})

        xdot, xd_next, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            x_flat,
            xd_flat,
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.xdot.read(xdot)["x"], np.array([1.0]))
        np.testing.assert_allclose(model.xd.read(xd_next)["d"], np.array([110.0]))
        np.testing.assert_allclose(model.y.read(y_flat)["x_out"], np.array([10.0]))
        np.testing.assert_allclose(model.y.read(y_flat)["d_out"], np.array([100.0]))

    def test_combined_dynamics_constrain_effects(self) -> None:
        @fr.block
        def FullBlock():
            q = fr.state("q", (2,))
            fr.output("q_out", q)
            fr.dynamics({q: fr.math.vector([0.1, 0.0])})
            fr.constrain({q: q / fr.math.norm(q)})
            fr.effects(norm_sq=fr.math.dot(q, q))

        @fr.system
        def S():
            FullBlock(name="fb")
            fr.export()

        model = _compile(S(name="sys"))
        x_flat = model.x.build({"q": np.array([1.0, 0.0])})

        _, _, _, effects_flat = model.continuous_fn(
            np.array([0.0]),
            x_flat,
            model.xd.build(),
            model.u.build(),
            model.p.build(),
        )
        effects = model.effects.read(effects_flat, by="path")
        norm_path = [k for k in model.effects.keys if "norm_sq" in k][0]
        np.testing.assert_allclose(effects[norm_path], np.array([1.0]))

        x, xd, y, effects = model.discrete_fn(
            np.array([0.0]),
            x_flat,
            model.xd.build(),
            model.u.build(),
            model.p.build(),
        )
        q_next = model.x.read(x)["q"]
        np.testing.assert_allclose(np.linalg.norm(q_next), 1.0, atol=1e-10)


# ============================================================================
# Category 3: Connection Tests
# ============================================================================


class TestConnections:
    """Test fr.connect() and >> operator."""

    def test_connect_direct_signal_to_port(self) -> None:
        @fr.block
        def Src():
            u = fr.input("u", (1,))
            fr.output("y", u * 2.0)

        @fr.block
        def Dst():
            v = fr.input("v", (1,))
            fr.output("z", v + 1.0)

        @fr.system
        def S():
            u = fr.input("u", (1,))
            src = Src(name="src")
            dst = Dst(name="dst")
            fr.connect(u, src.u)
            fr.connect(src.y, dst.v)
            fr.export(z=dst.z)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([3.0])})
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.y.read(y_flat)["z"], np.array([7.0]))

    def test_rshift_basic(self) -> None:
        @fr.block
        def Src():
            u = fr.input("u", (1,))
            fr.output("y", u * 3.0)

        @fr.block
        def Dst():
            v = fr.input("v", (1,))
            fr.output("z", v)

        @fr.system
        def S():
            u = fr.input("u", (1,))
            src = Src(name="src")
            dst = Dst(name="dst")
            u >> src.u
            src.y >> dst.v
            fr.export(z=dst.z)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([2.0])})
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.y.read(y_flat)["z"], np.array([6.0]))

    def test_rshift_chained(self) -> None:
        """Test a.y >> b.v chaining: connect(a.y, b.v)."""

        @fr.block
        def Src():
            u = fr.input("u", (1,))
            fr.output("y", u + 1.0)

        @fr.block
        def Mid():
            v = fr.input("v", (1,))
            fr.output("w", v + 1.0)

        @fr.block
        def Dst():
            x = fr.input("x", (1,))
            fr.output("z", x + 1.0)

        @fr.system
        def S():
            u = fr.input("u", (1,))
            a = Src(name="a")
            b = Mid(name="b")
            c = Dst(name="c")
            fr.connect(u, a.u)
            # Chain using output ports as sources:
            a.y >> b.v
            b.w >> c.x
            fr.export(z=c.z)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([0.0])})
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        # u=0 -> a.y=1 -> b.v=1 -> b.w=2 -> c.x=2 -> c.z=3
        np.testing.assert_allclose(model.y.read(y_flat)["z"], np.array([3.0]))

    def test_rshift_with_expression(self) -> None:
        @fr.block
        def Dst():
            v = fr.input("v", (1,))
            fr.output("z", v)

        @fr.system
        def S():
            u = fr.input("u", (1,))
            dst = Dst(name="dst")
            (u + 1.0) >> dst.v
            fr.export(z=dst.z)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([5.0])})
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.y.read(y_flat)["z"], np.array([6.0]))

    def test_connect_expression_to_port(self) -> None:
        @fr.block
        def Gain():
            v = fr.input("v", (1,))
            fr.output("y", v * 2.0)

        @fr.system
        def S():
            u = fr.input("u", (1,))
            g = Gain(name="g")
            fr.connect(u + fr.math.vector([3.0]), g.v)
            fr.export(y=g.y)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([2.0])})
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.y.read(y_flat)["y"], np.array([10.0]))

    def test_connect_system_input_to_export(self) -> None:
        @fr.block
        def Pass():
            u = fr.input("u", (2,))
            fr.output("y", u)

        @fr.system
        def S():
            u = fr.input("u", (2,))
            p = Pass(name="p")
            fr.connect(u, p.u)
            fr.export(y=p.y)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([7.0, 8.0])})
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.y.read(y_flat)["y"], np.array([7.0, 8.0]))


# ============================================================================
# Category 4: System Declaration Tests
# ============================================================================


class TestSystemDeclaration:
    """Test fr.export(), system inputs, and edge cases."""

    def test_export_single(self) -> None:
        @fr.block
        def B():
            u = fr.input("u", (1,))
            fr.output("y", u)

        @fr.system
        def S():
            u = fr.input("u", (1,))
            b = B(name="b")
            fr.connect(u, b.u)
            fr.export(y=b.y)

        schema = S(name="Root")._artifact_schema()
        _assert_port(schema["system_outputs"], "y", dim=[1], dtype="Float")

    def test_export_multiple(self) -> None:
        @fr.block
        def B():
            u = fr.input("u", (1,))
            fr.output("a", u)
            fr.output("b", u + 1.0)

        @fr.system
        def S():
            u = fr.input("u", (1,))
            b = B(name="b")
            fr.connect(u, b.u)
            fr.export(a=b.a, b=b.b)

        schema = S(name="Root")._artifact_schema()
        outputs = schema["system_outputs"]
        _assert_port(outputs, "a")
        _assert_port(outputs, "b")

    def test_export_expression(self) -> None:
        @fr.block
        def B():
            u = fr.input("u", (1,))
            fr.output("y", u)

        @fr.system
        def S():
            u = fr.input("u", (1,))
            b = B(name="b")
            fr.connect(u, b.u)
            fr.export(scaled=b.y * 2.0)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([3.0])})
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.y.read(y_flat)["scaled"], np.array([6.0]))

    def test_export_constant(self) -> None:
        @fr.system
        def S():
            fr.export(answer=42.0)

        model = _compile(S(name="sys"))
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            model.u.build(),
            model.p.build(),
        )
        np.testing.assert_allclose(model.y.read(y_flat)["answer"], np.array([42.0]))

    def test_empty_system_no_exports(self) -> None:
        @fr.system
        def S():
            pass

        model = _compile(S(name="empty"))
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            model.u.build(),
            model.p.build(),
        )
        assert len(y_flat) == 0

    def test_system_input_declaration(self) -> None:
        @fr.system
        def S():
            fr.input("cmd", (3,), dtype="Bool")
            fr.export()

        schema = S(name="Root")._artifact_schema()
        _assert_port(schema["system_inputs"], "cmd", dim=[3], dtype="Bool")


# ============================================================================
# Category 5: Subsystem Tests
# ============================================================================


class TestSubsystem:
    """Test nested @fr.system (subsystem) behavior."""

    def test_basic_subsystem_instantiation(self) -> None:
        @fr.system
        def Inner():
            x = fr.input("x", (1,))
            fr.export(y=x * 2.0)

        @fr.system
        def Outer():
            u = fr.input("u", (1,))
            inner = Inner(name="inner")
            u >> inner.x
            fr.export(out=inner.y)

        schema = Outer(name="Root")._artifact_schema()
        assert "subsystems" in schema
        assert any(s["name"] == "inner" for s in schema.get("subsystems", []))

    def test_connect_to_from_subsystem(self) -> None:
        @fr.system
        def Inner():
            err = fr.input("err", (1,))
            fr.export(cmd=2.0 * err)

        @fr.system
        def Outer():
            ref = fr.input("ref", (1,))
            inner = Inner(name="inner")
            ref >> inner.err
            fr.export(cmd=inner.cmd)

        model = _compile(Outer(name="sys"))
        u_flat = model.u.build({"ref": np.array([3.0])})
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.y.read(y_flat)["cmd"], np.array([6.0]))

    def test_nested_export_propagation(self) -> None:
        @fr.system
        def Inner():
            x = fr.input("x", (1,))
            fr.export(y=x + 1.0)

        @fr.system
        def Middle():
            x = fr.input("x", (1,))
            inner = Inner(name="inner")
            x >> inner.x
            fr.export(y=inner.y)

        @fr.system
        def Outer():
            u = fr.input("u", (1,))
            mid = Middle(name="mid")
            u >> mid.x
            fr.export(out=mid.y)

        model = _compile(Outer(name="sys"))
        u_flat = model.u.build({"u": np.array([5.0])})
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.y.read(y_flat)["out"], np.array([6.0]))


# ============================================================================
# Category 6: Error Path Tests
# ============================================================================


class TestErrorPaths:
    """Test that proper errors are raised for invalid API usage."""

    def test_param_without_dim_or_default(self) -> None:
        @fr.block
        def B():
            fr.param("missing")

        @fr.system
        def S():
            B(name="b")
            fr.export()

        with pytest.raises(TypeError, match="requires either dim or default"):
            S(name="Root")

    def test_ragged_sequence_inference(self) -> None:
        @fr.block
        def B():
            fr.output("bad", [[1.0], [2.0, 3.0]])

        @fr.system
        def S():
            B(name="b")
            fr.export()

        with pytest.raises(TypeError, match="ragged"):
            S(name="Root")

    def test_block_without_key_requires_explicit(self) -> None:
        @fr.block
        def B():
            u = fr.input("u", (1,))
            fr.output("y", u + 1.0)

        @fr.system
        def S():
            B()
            fr.export()

        with pytest.raises(TypeError, match="requires an explicit name"):
            S()

    def test_invalid_dim_negative(self) -> None:
        @fr.system
        def S():
            fr.input("u", (-3,))

        with pytest.raises(TypeError, match="non-negative"):
            S(name="Root")

    def test_invalid_dim_too_many_dims(self) -> None:
        @fr.system
        def S():
            fr.input("u", (3, 4, 5))

        with pytest.raises(TypeError, match="scalar/vector/matrix"):
            S(name="Root")

    def test_export_outside_system_is_error(self) -> None:
        @fr.block
        def B():
            u = fr.input("u", (1,))
            fr.output("y", u)
            with pytest.raises(RuntimeError, match="inside an @fr.system"):
                fr.export(y=u)


# ============================================================================
# Category 7: Runtime Execution Tests
# ============================================================================


class TestRuntimeExecution:
    """
    Test full compiled model execution through continuous_fn, discrete_fn, constrain_fn.
    """

    def test_continuous_fn_produces_correct_xdot_and_y(self) -> None:
        @fr.block
        def Integrator():
            x = fr.state("x", (1,))
            u = fr.input("u", (1,))
            fr.output("y", x)
            fr.dynamics({x: u})

        @fr.system
        def S():
            u = fr.input("u", (1,))
            b = Integrator(name="int")
            fr.connect(u, b.u)
            fr.export(y=b.y)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([2.0])})
        x_flat = model.x.build({"x": np.array([10.0])})

        xdot, _, y_flat, _ = model.continuous_fn(
            np.array([0.5]),
            x_flat,
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.xdot.read(xdot)["x"], np.array([2.0]))
        np.testing.assert_allclose(model.y.read(y_flat)["y"], np.array([10.0]))

    def test_discrete_fn_produces_correct_x_next(self) -> None:
        @fr.block
        def Integrator():
            x = fr.state("x", (1,))
            u = fr.input("u", (1,))
            fr.output("y", x)
            fr.dynamics({x: u})

        @fr.system
        def S():
            u = fr.input("u", (1,))
            b = Integrator(name="int")
            fr.connect(u, b.u)
            fr.export(y=b.y)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([2.0])})
        x_flat = model.x.build({"x": np.array([10.0])})

        x, xd, y, effects = model.discrete_fn(
            np.array([0.0]),
            x_flat,
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        # Euler integration: x_next ≈ x + dt * xdot = 10.0 + 0.01 * 2.0 = 10.02
        # y is captured from continuous_fn at t+dt (after Euler step, the new behavior)
        np.testing.assert_allclose(model.x.read(x)["x"], np.array([10.02]))
        np.testing.assert_allclose(model.y.read(y)["y"], np.array([10.02]))

    def test_constrain_fn_modifies_state(self) -> None:
        @fr.block
        def Normalizer():
            q = fr.state("q", (2,))
            fr.output("q_out", q)
            fr.dynamics({q: fr.math.vector([100.0, 0.0])})
            fr.constrain({q: q / fr.math.norm(q)})

        @fr.system
        def S():
            Normalizer(name="n")
            fr.export()

        model = _compile(S(name="sys"))
        x_flat = model.x.build({"q": np.array([3.0, 4.0])})

        x, xd, y, effects = model.discrete_fn(
            np.array([0.0]),
            x_flat,
            model.xd.build(),
            model.u.build(),
            model.p.build(),
        )
        q = model.x.read(x)["q"]
        np.testing.assert_allclose(np.linalg.norm(q), 1.0, atol=1e-10)

    def test_multi_block_execution_order(self) -> None:
        @fr.block
        def A():
            u = fr.input("u", (1,))
            fr.output("y", u * 2.0)

        @fr.block
        def B():
            v = fr.input("v", (1,))
            fr.output("z", v + 1.0)

        @fr.system
        def S():
            u = fr.input("u", (1,))
            a = A(name="a")
            b = B(name="b")
            fr.connect(u, a.u)
            fr.connect(a.y, b.v)
            fr.export(z=b.z)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([5.0])})
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.y.read(y_flat)["z"], np.array([11.0]))

    def test_param_defaults_in_runtime(self) -> None:
        @fr.block
        def Gain():
            u = fr.input("u", (1,))
            k = fr.param("k", default=3.0)
            fr.output("y", k * u)

        @fr.system
        def S():
            u = fr.input("u", (1,))
            g = Gain(name="g")
            fr.connect(u, g.u)
            fr.export(y=g.y)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([4.0])})

        p_flat = model.p.build()
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            u_flat,
            p_flat,
        )
        np.testing.assert_allclose(model.y.read(y_flat)["y"], np.array([12.0]))

        p_flat = model.p.build({"k": np.array([5.0])})
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            u_flat,
            p_flat,
        )
        np.testing.assert_allclose(model.y.read(y_flat)["y"], np.array([20.0]))

    def test_discrete_fn_updates_discrete_state(self) -> None:
        @fr.block
        def Accumulator():
            total = fr.dstate("total", (1,))
            inc = fr.input("inc", (1,))
            fr.output("out", total)
            fr.next_step({total: total + inc})

        @fr.system
        def S():
            u = fr.input("u", (1,))
            acc = Accumulator(name="acc")
            fr.connect(u, acc.inc)
            fr.export(y=acc.out)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"u": np.array([5.0])})
        xd_flat = model.xd.build({"total": np.array([100.0])})

        _, xd_next, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            xd_flat,
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(model.xd.read(xd_next)["total"], np.array([105.0]))

    def test_empty_system_runtime(self) -> None:
        @fr.system
        def S():
            pass

        model = _compile(S(name="empty"))
        xdot, xd_next, y_flat, effects_flat = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            model.u.build(),
            model.p.build(),
        )
        assert len(xdot) == 0
        assert len(xd_next) == 0
        assert len(y_flat) == 0
        assert len(effects_flat) == 0


# ============================================================================
# Category 8: Resource Tests
# ============================================================================


class TestResource:
    """Test fr.resource.interpolator() declaration and runtime."""

    def test_interpolator_declaration(self) -> None:
        @fr.block
        def Lookup():
            alpha = fr.input("alpha", (1,))
            cl_table = _resource_ns.interpolator(
                name="cl",
                grid_points=[np.linspace(-10, 30, 5)],
                values=np.array([0.1, 0.5, 1.0, 0.5, 0.1]),
                method="linear",
            )
            fr.output("cl", cl_table(alpha))

        @fr.system
        def S():
            alpha = fr.input("alpha", (1,))
            lk = Lookup(name="lk")
            fr.connect(alpha, lk.alpha)
            fr.export(cl=lk.cl)

        schema = S(name="Root")._artifact_schema()
        assert any("cl" in p for p in schema["resources"])
        resource_paths = S(name="Root2").resource_paths
        assert any("cl" in p for p in resource_paths), (
            f"resource 'cl' not in {resource_paths}"
        )

    def test_interpolator_runtime_evaluation(self) -> None:
        @fr.block
        def Lookup():
            alpha = fr.input("alpha", (1,))
            cl_table = _resource_ns.interpolator(
                name="cl",
                grid_points=[np.array([0.0, 1.0, 2.0])],
                values=np.array([10.0, 20.0, 30.0]),
                method="linear",
            )
            fr.output("cl", cl_table(alpha))

        @fr.system
        def S():
            alpha = fr.input("alpha", (1,))
            lk = Lookup(name="lk")
            fr.connect(alpha, lk.alpha)
            fr.export(cl=lk.cl)

        model = _compile(S(name="sys"))
        u_flat = model.u.build({"alpha": np.array([0.5])})
        # Pass resource_data to continuous_fn for the interpolator lookup
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        np.testing.assert_allclose(
            model.y.read(y_flat)["cl"], np.array([15.0]), atol=0.1
        )


# ============================================================================
# Category 9: Integration Tests
# ============================================================================


class TestIntegration:
    """End-to-end integration tests matching IDEAL_API_DESIGN examples."""

    def test_spring_mass_system(self) -> None:
        @fr.block
        def SpringMass():
            x = fr.state("x", (1,))
            xv = fr.state("xv", (1,))
            f = fr.input("f", (1,))
            m = fr.param("m", default=1.0)
            k = fr.param("k", default=1.0)
            c = fr.param("c", default=0.1)
            fr.output("pos", x)
            fr.output("vel", xv)
            fr.output("energy", 0.5 * m * xv * xv + 0.5 * k * x * x)
            fr.dynamics({x: xv, xv: (f - c * xv - k * x) / m})

        @fr.system
        def ClosedLoop():
            ref = fr.input("ref", (1,))
            plant = SpringMass(name="plant")
            ref >> plant.f
            fr.export(x_out=plant.pos, v_out=plant.vel, energy_out=plant.energy)

        model = _compile(ClosedLoop(name="cl"))
        u_flat = model.u.build({"ref": np.array([0.0])})
        x_flat = model.x.build({"x": np.array([1.0]), "xv": np.array([0.0])})
        p_flat = model.p.build(
            {"m": np.array([2.0]), "k": np.array([10.0]), "c": np.array([1.0])}
        )

        xdot, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            x_flat,
            model.xd.build(),
            u_flat,
            p_flat,
        )
        xdot_g = model.xdot.read(xdot)
        y_g = model.y.read(y_flat)

        np.testing.assert_allclose(xdot_g["x"], np.array([0.0]))
        np.testing.assert_allclose(xdot_g["xv"], np.array([-5.0]))
        np.testing.assert_allclose(y_g["x_out"], np.array([1.0]))
        np.testing.assert_allclose(y_g["v_out"], np.array([0.0]))
        np.testing.assert_allclose(y_g["energy_out"], np.array([5.0]))

    def test_two_block_feedforward(self) -> None:
        @fr.block
        def Plant():
            x = fr.state("x", (1,))
            u = fr.input("u", (1,))
            fr.output("y", x)
            fr.dynamics({x: u})

        @fr.block
        def Controller():
            e = fr.input("e", (1,))
            kp = fr.param("kp", default=2.0)
            fr.output("cmd", kp * e)

        @fr.system
        def Feedforward():
            ref = fr.input("ref", (1,))
            plant = Plant(name="plant")
            ctrl = Controller(name="ctrl")
            ref >> ctrl.e
            ctrl.cmd >> plant.u
            fr.export(y=plant.y)

        model = _compile(Feedforward(name="ff"))
        u_flat = model.u.build({"ref": np.array([5.0])})
        x_flat = model.x.build({"x": np.array([0.0])})
        p_flat = model.p.build({"kp": np.array([2.0])})

        xdot, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            x_flat,
            model.xd.build(),
            u_flat,
            p_flat,
        )
        np.testing.assert_allclose(model.xdot.read(xdot)["x"], np.array([10.0]))
        np.testing.assert_allclose(model.y.read(y_flat)["y"], np.array([0.0]))

    def test_multi_input_multi_output_system(self) -> None:
        @fr.block
        def Adder():
            a = fr.input("a", (1,))
            b = fr.input("b", (1,))
            fr.output("sum", a + b)

        @fr.block
        def Multiplier():
            x = fr.input("x", (1,))
            y = fr.input("y", (1,))
            fr.output("prod", x * y)

        @fr.system
        def Calc():
            u1 = fr.input("u1", (1,))
            u2 = fr.input("u2", (1,))
            add = Adder(name="add")
            mul = Multiplier(name="mul")
            fr.connect(u1, add.a)
            fr.connect(u2, add.b)
            fr.connect(add.sum, mul.x)
            fr.connect(u2, mul.y)
            fr.export(s=add.sum, p=mul.prod)

        model = _compile(Calc(name="calc"))
        u_flat = model.u.build({"u1": np.array([3.0]), "u2": np.array([4.0])})
        _, _, y_flat, _ = model.continuous_fn(
            np.array([0.0]),
            model.x.build(),
            model.xd.build(),
            u_flat,
            model.p.build(),
        )
        y_g = model.y.read(y_flat)
        np.testing.assert_allclose(y_g["s"], np.array([7.0]))
        np.testing.assert_allclose(y_g["p"], np.array([28.0]))
