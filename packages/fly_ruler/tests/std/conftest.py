"""
Pytest configuration and fixtures for fly_ruler_std tests.
"""

from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
import numpy as np
import pytest
from fly_ruler_core import CasadiModel, CompiledModel, JaxArray, NumpyArray
from fly_ruler_std.blocks.continous import StateSpace


class _NumpyMiniBackend:
    """Minimal NumPy backend for compilation tests.

    This is the flat-vector pack/unpack class required by
    Compiler.compile(), NOT a full MathBackend.
    """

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
    def ones(shape: tuple[int, ...]) -> np.ndarray:
        return np.ones(shape)

    @staticmethod
    def eye(n: int) -> np.ndarray:
        return np.eye(n)

    @staticmethod
    def reshape(x: np.ndarray, shape: tuple[int, ...]) -> np.ndarray:
        return np.reshape(x, shape)

    @staticmethod
    def concatenate(arrays: list[np.ndarray], axis: int = 0) -> np.ndarray:
        return np.concatenate(arrays, axis=axis)

    @staticmethod
    def flatten(x: np.ndarray) -> np.ndarray:
        return np.asarray(x).flatten()


@pytest.fixture
def numpy_mini_backend():
    """Provide the minimal NumPy backend for compilation tests."""
    return _NumpyMiniBackend


def _make_env_ir() -> fr.PyIrBuilder:
    @fr.system
    def EnvironmentSystem() -> None:
        u = fr.input("control_input", (1,))
        plant = StateSpace(
            "plant",
            StateSpace.Config(xdim=2, udim=1, ydim=1),
        )
        u >> plant.u
        fr.export(position=plant.y)

    return EnvironmentSystem.build("EnvironmentSystem")


@pytest.fixture
def env_numpy_model() -> CompiledModel[NumpyArray]:
    return fr.Compiler(fr.CompilerSpec(integrator="rk4", dt=0.01)).compile(
        _make_env_ir(), target=fr.targets.numpy
    )


@pytest.fixture
def env_jax_model() -> CompiledModel[JaxArray]:
    return fr.Compiler(fr.CompilerSpec(integrator="rk4", dt=0.01)).compile(
        _make_env_ir(), target=fr.targets.jax
    )


@pytest.fixture
def env_casadi_model() -> CasadiModel:
    return fr.Compiler(fr.CompilerSpec(integrator="rk4", dt=0.01)).compile(
        _make_env_ir(), target=fr.targets.casadi
    )
