"""
Tests for CompiledModel VariableSpace using Signal-first API.
"""

from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core.core.runtime.backend import MathBackend
from fly_ruler_core.integrator import ContinuousODE, Integrator


class _NumpyMiniBackend(MathBackend[Any]):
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


_NumpyMiniBackend.__abstractmethods__ = frozenset()


class _PassthroughIntegrator(Integrator[Any]):
    def step(self, t: Any, x: Any, ode_fn: ContinuousODE[Any]) -> Any:
        return x


def _compile(ir: fr.PyIrBuilder) -> fr.CompiledModel[Any]:
    return fr.Compiler(
        fr.CompilerSpec(integrator_cls=_PassthroughIntegrator, dt=0.01)
    ).compile(ir, backend=_NumpyMiniBackend)


# ---- Test components ----


@fr.block
def VariableComp():
    fr.input("u", (1,), unit="N", description="Input")
    fr.state("x", (1,), unit="m", description="State")
    fr.dstate("mem", (1,), description="Memory")
    fr.param("gain", (1,), default=np.array([2.0]), description="Gain")
    return fr.io(
        y=fr.output(fr.input("u", (1,)), dim=(1,), unit="m", description="Output"),
        # Re-declare for dynamics (needs the state signal)
    )


@fr.block
def SO3Comp():
    fr.state("quat", (4,), manifold="SO3", description="SO3 attitude")
    return fr.io(dynamics=fr.dynamics({}))


# V2 — keep to rewrite:


@fr.block
def VariableBlock():
    u = fr.input("u", (1,), unit="N", description="Input")
    x = fr.state("x", (1,), unit="m", description="State")
    mem = fr.dstate("mem", (1,), description="Memory")
    fr.param("gain", (1,), default=np.array([2.0]), description="Gain")
    return fr.io(
        y=fr.output(u, dim=(1,), unit="m", description="Output"),
        dynamics=fr.dynamics({x: u}),
        next_step=fr.next_step({mem: mem}),
    )


@fr.block
def SO3Block():
    q = fr.state("quat", (4,), manifold="SO3", description="SO3 attitude")
    # Use a simple constant-rate dummy derivative
    omega = fr.math.vector([0.0, 0.0, 1.0])
    return fr.io(dynamics=fr.dynamics({q: omega}))


# ---- Tests ----


def test_variable_spaces_collect_top_level_names_and_metadata() -> None:
    @fr.system
    def Sys():
        u = fr.input("command", (1,))
        b = VariableBlock(key="block")
        fr.connect(u, b.u)
        return fr.outputs(position=b.y)

    ir = Sys(backend=_NumpyMiniBackend, name="vars")
    model = _compile(ir)

    assert model.u.names() == ["command"]
    assert model.y.names() == ["position"]
    assert model.x.names() == ["x"]
    assert model.xd.names() == ["mem"]
    assert model.p.names() == ["gain"]

    # Verify metadata dimensions from VariableRef
    assert model.p["gain"].dim == (1,)


def test_so3_state_has_tangent_variable_space() -> None:
    @fr.system
    def Sys():
        SO3Block(key="rb")
        return fr.outputs()

    ir = Sys(backend=_NumpyMiniBackend, name="so3")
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
    np.testing.assert_allclose(xdot, np.array([0.0, 0.0, 1.0]))


def test_variable_space_build_and_read_match() -> None:
    @fr.system
    def Sys():
        u = fr.input("command", (1,))
        b = VariableBlock(key="block")
        fr.connect(u, b.u)
        return fr.outputs(position=b.y)

    ir = Sys(backend=_NumpyMiniBackend, name="vars")
    model = _compile(ir)

    # build and read round-trips
    u_flat = model.u.build({"command": np.array([3.0])})
    np.testing.assert_allclose(model.u.read(u_flat)["command"], np.array([3.0]))

    x_flat = model.x.build({"x": np.array([4.0])})
    np.testing.assert_allclose(model.x.read(x_flat)["x"], np.array([4.0]))

    p_flat = model.p.build({"gain": np.array([6.0])})
    np.testing.assert_allclose(model.p.read(p_flat)["gain"], np.array([6.0]))


def test_variable_space_qualifies_conflicting_auto_names() -> None:
    @fr.system
    def Sys():
        a = VariableBlock(key="a")
        b = VariableBlock(key="b")
        ua = fr.input("a_command", (1,))
        ub = fr.input("b_command", (1,))
        fr.connect(ua, a.u)
        fr.connect(ub, b.u)
        return fr.outputs()

    ir = Sys(backend=_NumpyMiniBackend, name="vars")
    model = _compile(ir)

    # both blocks have "x", "mem", "gain" → qualified names
    assert model.x.names() == ["a.x", "b.x"]
    assert model.p.names() == ["a.gain", "b.gain"]

    # build with qualified names
    p_flat = model.p.build({"a.gain": np.array([1.0]), "b.gain": np.array([3.0])})
    np.testing.assert_allclose(p_flat, np.array([1.0, 3.0]))
