"""
Tests for CompiledModel VariableView using Signal-first API.
"""

from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
import numpy as np
import pytest


class _NumpyMiniBackend:
    @staticmethod
    def vector(data: Any) -> np.ndarray:
        return np.asarray(data).flatten()

    @staticmethod
    def scalar(value: float) -> np.ndarray:
        return np.asarray([value], dtype=float)

    @staticmethod
    def matrix(data: Any) -> np.ndarray:
        return np.asarray(data)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> np.ndarray:
        return np.zeros(shape)

    @staticmethod
    def ones(shape: tuple[int, ...]) -> np.ndarray:
        return np.ones(shape)

    @staticmethod
    def eye(n: int) -> np.ndarray:
        return np.eye(n)

    @staticmethod
    def reshape(x: Any, shape: tuple[int, ...]) -> np.ndarray:
        return np.reshape(x, shape)

    @staticmethod
    def flatten(x: Any) -> np.ndarray:
        return np.asarray(x).flatten()

    @staticmethod
    def concatenate(arrays: list[np.ndarray], axis: int = 0) -> np.ndarray:
        return np.concatenate(arrays, axis=axis)


def _compile(ir: fr.PyIrBuilder) -> fr.CompiledModel[Any]:
    return fr.Compiler(fr.CompilerSpec(dt=0.01)).compile(ir, target=fr.targets.numpy)


# ---- Test components ----


@fr.block
def VariableBlock():
    u = fr.input("u", (1,), unit="N", description="Input")
    x = fr.state("x", (1,), unit="m", description="State")
    mem = fr.dstate("mem", (1,), description="Memory")
    fr.param("gain", default=np.array([2.0]), description="Gain")
    fr.output("y", u, unit="m", description="Output")
    fr.dynamics({x: u})
    fr.next_step({mem: mem})


@fr.block
def SO3Block():
    q = fr.state("quat", (4,), manifold="SO3", description="SO3 attitude")
    # Use a simple constant-rate dummy derivative on SO3 tangent
    omega = fr.math.vector([0.0, 0.0, 1.0])
    fr.dynamics({q: omega})


# ---- Tests ----


def test_variable_spaces_collect_top_level_names_and_metadata() -> None:
    @fr.system
    def Sys():
        u = fr.input("command", (1,))
        b = VariableBlock("block")
        fr.connect(u, b.u)
        fr.export(position=b.y)

    ir = Sys.build("vars")
    model = _compile(ir)

    assert model.u.names == ["command"]
    assert model.y.names == ["position"]
    assert model.x.names == ["x"]
    assert model.xd.names == ["mem"]
    assert model.p.names == ["gain"]

    # Verify metadata dimensions from VariableInfo
    assert model.p["gain"].dim == (1,)


def test_so3_state_has_tangent_variable_space() -> None:
    @fr.system
    def Sys():
        SO3Block("rb")
        fr.export()

    ir = Sys.build("so3")
    model = _compile(ir)

    assert model.x["quat"].dim == (4,)
    assert model.xdot["quat"].dim == (3,)

    xdot, _xd, _y, _mon = model.continuous_fn(
        np.array([0.0]),
        model.x.build({"quat": np.array([1.0, 0.0, 0.0, 0.0])}),
        model.xd.build({}),
        model.u.build({}),
        model.p.build({}),
    )
    np.testing.assert_allclose(np.asarray(xdot).reshape(-1), [0.0, 0.0, 1.0])


def test_variable_space_build_and_read_match() -> None:
    @fr.system
    def Sys():
        u = fr.input("command", (1,))
        b = VariableBlock("block")
        fr.connect(u, b.u)
        fr.export(position=b.y)

    ir = Sys.build("vars")
    model = _compile(ir)

    # build and read round-trips
    u_flat = model.u.build({"command": np.array([3.0])})
    np.testing.assert_allclose(
        model.u.read(u_flat)["command"].reshape(-1), np.array([3.0])
    )

    x_flat = model.x.build({"x": np.array([4.0])})
    np.testing.assert_allclose(model.x.read(x_flat)["x"].reshape(-1), np.array([4.0]))

    p_flat = model.p.build({"gain": np.array([6.0])})
    np.testing.assert_allclose(
        model.p.read(p_flat)["gain"].reshape(-1), np.array([6.0])
    )


def test_variable_space_qualifies_conflicting_auto_names() -> None:
    @fr.system
    def Sys():
        a = VariableBlock("a")
        b = VariableBlock("b")
        ua = fr.input("a_command", (1,))
        ub = fr.input("b_command", (1,))
        fr.connect(ua, a.u)
        fr.connect(ub, b.u)
        fr.export()

    ir = Sys.build("vars")
    model = _compile(ir)

    # both blocks have "x", "mem", "gain" → qualified names
    assert model.x.names == ["a.x", "b.x"]
    assert model.p.names == ["a.gain", "b.gain"]

    # build with qualified names
    p_flat = model.p.build({"a.gain": np.array([1.0]), "b.gain": np.array([3.0])})
    np.testing.assert_allclose(p_flat.reshape(-1), np.array([1.0, 3.0]))


def _matrix_io_system() -> fr.PyIrBuilder:
    @fr.system
    def Sys() -> None:
        fr.input("vector", (2,))
        fr.input("matrix", (2, 2))
        fr.export()

    return Sys.build("matrix_io")


@pytest.mark.parametrize("backend_name", ["numpy", "casadi", "jax"])
def test_reading_numpy_host_vector_preserves_numpy_values(backend_name: str) -> None:
    backend = {
        "numpy": fr.targets.numpy,
        "casadi": fr.targets.casadi,
        "jax": fr.targets.jax,
    }[backend_name]
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        _matrix_io_system(), target=backend
    )

    flat = np.arange(model.n_u, dtype=np.float64)
    values = model.u.read(flat, by="path")

    assert all(isinstance(value, np.ndarray) for value in values.values())
    np.testing.assert_array_equal(
        values["Root::vector"], flat[model.u.slice_for("Root::vector")]
    )
    np.testing.assert_array_equal(
        values["Root::matrix"],
        flat[model.u.slice_for("Root::matrix")].reshape(2, 2),
    )


def test_casadi_build_and_read_preserve_symbolic_matrix_type() -> None:
    ca = pytest.importorskip("casadi")
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        _matrix_io_system(), target=fr.targets.casadi
    )
    vector = ca.SX.sym("vector", 2)
    matrix = ca.SX.sym("matrix", 2, 2)

    flat = model.u.build({"Root::vector": vector, "Root::matrix": matrix})
    values = model.u.read(flat, by="path")

    assert isinstance(flat, ca.SX)
    assert isinstance(values["Root::vector"], ca.SX)
    assert isinstance(values["Root::matrix"], ca.SX)
    assert values["Root::vector"].shape == (2, 1)
    assert values["Root::matrix"].shape == (2, 2)
    recovered = ca.Function(
        "recover",
        [vector, matrix],
        [values["Root::vector"], values["Root::matrix"]],
    )
    recovered_vector, recovered_matrix = recovered(
        np.array([1.0, 2.0]), np.array([[3.0, 4.0], [5.0, 6.0]])
    )
    np.testing.assert_array_equal(np.asarray(recovered_vector).reshape(-1), [1.0, 2.0])
    np.testing.assert_array_equal(
        np.asarray(recovered_matrix), [[3.0, 4.0], [5.0, 6.0]]
    )


@pytest.mark.parametrize("backend_name", ["numpy", "casadi", "jax"])
def test_build_rejects_wrong_variable_size_with_path(backend_name: str) -> None:
    backend = {
        "numpy": fr.targets.numpy,
        "casadi": fr.targets.casadi,
        "jax": fr.targets.jax,
    }[backend_name]
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        _matrix_io_system(), target=backend
    )

    with pytest.raises(ValueError, match="Root::matrix.*expected 4 values"):
        model.u.build({"Root::matrix": np.ones(3)})


@pytest.mark.parametrize("backend_name", ["numpy", "casadi", "jax"])
def test_read_rejects_wrong_flat_vector_size(backend_name: str) -> None:
    backend = {
        "numpy": fr.targets.numpy,
        "casadi": fr.targets.casadi,
        "jax": fr.targets.jax,
    }[backend_name]
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        _matrix_io_system(), target=backend
    )

    with pytest.raises(ValueError, match=f"expected flat u vector with {model.n_u}"):
        model.u.read(np.zeros(model.n_u - 1))


@pytest.mark.parametrize("backend_name", ["numpy", "casadi", "jax"])
def test_to_numpy_returns_owned_c_order_float64_array(backend_name: str) -> None:
    backend = {
        "numpy": fr.targets.numpy,
        "casadi": fr.targets.casadi,
        "jax": fr.targets.jax,
    }[backend_name]
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        _matrix_io_system(), target=backend
    )
    backend_value = model.u.build(
        {
            "Root::vector": [1.0, 2.0],
            "Root::matrix": [[3.0, 4.0], [5.0, 6.0]],
        }
    )

    original = model.to_numpy(backend_value, copy=False).copy()
    host = model.to_numpy(backend_value)

    assert host.dtype == np.float64
    assert host.flags.c_contiguous
    assert host.flags.writeable
    host.flat[0] = 42.0
    np.testing.assert_array_equal(model.to_numpy(backend_value, copy=False), original)


def test_to_numpy_rejects_symbolic_casadi_values() -> None:
    ca = pytest.importorskip("casadi")
    model = fr.Compiler(fr.CompilerSpec(cache_policy="off")).compile(
        _matrix_io_system(), target=fr.targets.casadi
    )

    with pytest.raises(TypeError, match="free variables"):
        model.to_numpy(ca.SX.sym("symbolic", 2))

    np.testing.assert_array_equal(model.to_numpy(ca.MX([1.0, 2.0])), [[1.0], [2.0]])


def test_old_runtime_symbols_are_not_public() -> None:
    assert not hasattr(fr, "SymbolGroup")
    assert not hasattr(fr, "VariableRef")
    assert not hasattr(fr, "VariableSpace")
    assert not hasattr(fr, "ModelMixin")
