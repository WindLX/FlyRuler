"""
Tests for compiled parameter defaults using Signal-first API.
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
    def matrix(data: Any) -> np.ndarray:
        return np.asarray(data)

    @staticmethod
    def scalar(value: float) -> np.ndarray:
        return np.asarray([value], dtype=float)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> np.ndarray:
        return np.zeros(shape)

    @staticmethod
    def flatten(x: Any) -> np.ndarray:
        return np.asarray(x).flatten()

    @staticmethod
    def concatenate(arrays: list[np.ndarray], axis: int = 0) -> np.ndarray:
        return np.concatenate(arrays, axis=axis)

    def ones(shape: tuple[int, ...]) -> np.ndarray:
        return np.ones(shape)

    def eye(n: int) -> np.ndarray:
        return np.eye(n)

    def reshape(x: Any, shape: tuple[int, ...]) -> np.ndarray:
        return np.reshape(x, shape)


_NumpyMiniBackend.__abstractmethods__ = frozenset()


class _PassthroughIntegrator(Integrator[Any]):
    def step(self, t: Any, x: Any, ode_fn: ContinuousODE[Any]) -> Any:
        return x


def _compile(ir: fr.PyIrBuilder) -> fr.CompiledModel[Any]:
    return fr.Compiler(
        fr.CompilerSpec(integrator_cls=_PassthroughIntegrator, dt=0.01)
    ).compile(ir, backend=_NumpyMiniBackend)


@fr.block
def ParamDefaultsComp():
    fr.param("gain", (1,), default=np.array([2.5]))
    fr.param("matrix", (2, 2), default=np.array([[1.0, 0.0], [0.0, 1.0]]))
    return fr.io()


def test_build_p_uses_declared_param_defaults() -> None:
    @fr.system
    def Sys():
        ParamDefaultsComp(key="block")
        return fr.outputs()

    ir = Sys(backend=_NumpyMiniBackend, name="default_param_test")
    model = _compile(ir)

    p = model.build_p()
    np.testing.assert_allclose(p, np.array([2.5, 1.0, 0.0, 0.0, 1.0]))
    assert model.param_defaults["Root.block::gain"] == [2.5]


def test_build_p_overrides_only_provided_params() -> None:
    @fr.system
    def Sys():
        ParamDefaultsComp(key="block")
        return fr.outputs()

    ir = Sys(backend=_NumpyMiniBackend, name="default_param_override_test")
    model = _compile(ir)

    p = model.build_p({"Root.block::gain": np.array([4.0])})
    np.testing.assert_allclose(p, np.array([4.0, 1.0, 0.0, 0.0, 1.0]))
