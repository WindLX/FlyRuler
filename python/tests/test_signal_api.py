from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core._core import PyCompiler, PyResource, PySignal, expr
from fly_ruler_core.core.runtime.backend import MathBackend
from fly_ruler_core.integrator import ContinuousODE, Integrator


class _NumpyMiniBackend(MathBackend[Any]):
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

    @staticmethod
    def clip(x: Any, lower: Any, upper: Any) -> np.ndarray:
        return np.clip(x, lower, upper)


_NumpyMiniBackend.__abstractmethods__ = frozenset()


class _PassthroughIntegrator(Integrator[Any]):
    def step(self, t: Any, x: Any, ode_fn: ContinuousODE[Any]) -> Any:
        return x


def _compile(
    builder: fr.PyIrBuilder, backend: type = _NumpyMiniBackend
) -> fr.CompiledModel[Any]:
    return fr.Compiler(
        fr.CompilerSpec(integrator_cls=_PassthroughIntegrator, dt=0.01)
    ).compile(builder, backend=backend)


def test_old_public_imports_are_absent() -> None:
    assert not hasattr(fr, "System")
    assert hasattr(fr, "block")
    assert hasattr(fr, "BlockDefinition")
    assert hasattr(fr, "BlockHandle")


def test_signal_bool_is_invalid() -> None:
    with pytest.raises(TypeError, match="Signal cannot be used"):
        bool(fr.math.vector([1.0]))


def test_rust_backed_signal_authoring_handle_builds_expr_nodes() -> None:
    x = PySignal("x", [3], kind="input", path="Root.b::x")
    y = expr("add", x, 1.0)
    table = PyResource("Root::table", "table", "interpolator", {"method": "linear"})

    payload = y.to_expr_dict()
    assert payload["kind"] == "signal"
    assert payload["expr"]["op"] == "add"
    assert (x + 2.0).T.to_expr_dict()["expr"]["op"] == "transpose"
    assert table(x).to_expr_dict()["expr"]["op"] == "resource_call"
    with pytest.raises(TypeError, match="Signal cannot be used"):
        bool(x)


def test_component_requires_explicit_key_and_stable_paths() -> None:
    @fr.block
    def Gain():
        u = fr.input("u", (1,))
        fr.output("y", u, dim=(1,))

    @fr.system
    def Bad():
        Gain()
        return fr.outputs()

    with pytest.raises(TypeError, match="requires an explicit key"):
        Bad(backend=_NumpyMiniBackend)

    @fr.system
    def Good():
        g = Gain(key="g")
        return fr.outputs(y=g.y)

    sys = Good(backend=_NumpyMiniBackend, name="good")
    d = sys.to_schema_dict()
    assert d["blocks"]["Root.g"]["outputs"]["y"]["path"] == "Root.g::y"


def test_system_ir_can_compile_through_rust_owned_object_entry() -> None:
    @fr.block
    def Gain():
        u = fr.input("u", (1,))
        fr.output("y", u + 1.0, dim=(1,))

    @fr.system
    def Sys():
        u = fr.input("u", (1,))
        g = Gain(key="g")
        fr.connect(u, g.u)
        return fr.outputs(y=g.y)

    sys = Sys(backend=_NumpyMiniBackend, name="rust_ir_entry")
    builder = sys  # Now returns PyIrBuilder
    plan = PyCompiler.compile_from_builder(builder)

    assert builder.name == "rust_ir_entry"
    assert builder.block_count == 1
    assert plan.block_programs
    program = next(iter(plan.block_programs.values()))
    assert program.path == "Root.g"
    assert "y" in program.input_outputs
    assert program.input_outputs["y"].kind == "signal"


def test_stateless_system_expression_compiles_and_traces_effect() -> None:
    @fr.block
    def Sum():
        a = fr.input("a", (1,))
        b = fr.input("b", (1,))
        y = a + b
        fr.output("y", y, dim=(1,))
        fr.effects(sum_value=y)

    @fr.system
    def Sys():
        a = fr.input("a", (1,))
        b = fr.input("b", (1,))
        s = Sum(key="sum")
        fr.connect(a, s.a)
        fr.connect(b, s.b)
        return fr.outputs(y=s.y)

    model = _compile(Sys(backend=_NumpyMiniBackend, name="sum"))
    u = model.u.build({"a": np.array([2.0]), "b": np.array([3.0])})
    _, _, y_flat, monitor = model.continuous_fn(
        np.array([0.0]), model.x.build(), model.xd.build(), u, model.p.build()
    )

    np.testing.assert_allclose(model.y.read(y_flat)["y"], np.array([5.0]))
    assert any(path.endswith("sum::sum_value") for path in model.probe_keys)
    np.testing.assert_allclose(model.get_monitor(monitor)[model.probe_keys[0]], [5.0])


def test_continuous_dynamics_and_param_defaults_compile() -> None:
    @fr.block
    def GainIntegrator():
        x = fr.state("x", (1,))
        u = fr.input("u", (1,))
        gain = fr.param("gain", (1,), default=[2.0])
        fr.output("y", x, dim=(1,))
        fr.dynamics({x: gain * u})

    @fr.system
    def Sys():
        u = fr.input("u", (1,))
        block = GainIntegrator(key="plant")
        fr.connect(u, block.u)
        return fr.outputs(y=block.y)

    model = _compile(Sys(backend=_NumpyMiniBackend, name="plant"))
    u = model.u.build({"u": np.array([4.0])})
    xdot, _, y_flat, _ = model.continuous_fn(
        np.array([0.0]),
        model.x.build({"x": np.array([7.0])}),
        model.xd.build(),
        u,
        model.p.build(),
    )

    np.testing.assert_allclose(model.xdot.read(xdot)["x"], np.array([8.0]))
    np.testing.assert_allclose(model.y.read(y_flat)["y"], np.array([7.0]))
