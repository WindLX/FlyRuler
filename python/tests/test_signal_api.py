from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
import numpy as np
import pytest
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


def _compile(system: fr.SystemIR) -> fr.CompiledModel[Any]:
    return fr.Compiler(
        fr.CompilerSpec(integrator_cls=_PassthroughIntegrator, dt=0.01)
    ).compile(system)


def test_old_public_imports_are_absent() -> None:
    assert not hasattr(fr, "System")
    assert hasattr(fr, "block")
    assert hasattr(fr, "BlockDefinition")
    assert hasattr(fr, "BlockHandle")


def test_signal_bool_is_invalid() -> None:
    with pytest.raises(TypeError, match="Signal cannot be used"):
        bool(fr.math.vector([1.0]))


def test_component_requires_explicit_key_and_stable_paths() -> None:
    @fr.block
    def Gain():
        u = fr.input("u", (1,))
        return fr.io(y=fr.output(u, dim=(1,)))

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
    assert sys.blocks["Root.g"].outputs["y"].path == "Root.g::y"


def test_stateless_system_expression_compiles_and_traces_effect() -> None:
    @fr.block
    def Sum():
        a = fr.input("a", (1,))
        b = fr.input("b", (1,))
        y = a + b
        return fr.io(
            y=fr.output(y, dim=(1,)),
            effects=fr.effects(sum_value=y),
        )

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
        return fr.io(
            y=fr.output(x, dim=(1,)),
            dynamics=fr.dynamics({x: gain * u}),
        )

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
