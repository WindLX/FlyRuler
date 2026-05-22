"""Tests for compiled parameter defaults."""

from __future__ import annotations

from typing import Any

import numpy as np
from fly_ruler_core.compiler import Compiler, CompilerSpec
from fly_ruler_core.core.backend import MathBackend
from fly_ruler_core.core.block import ConfiglessBlock
from fly_ruler_core.core.interface import BlockConfig, BlockDefinition
from fly_ruler_core.core.system import System
from fly_ruler_core.integrator import ContinuousODE, Integrator


class _NumpyMiniBackend(MathBackend[Any]):
    @staticmethod
    def vector(data: Any) -> np.ndarray:
        return np.asarray(data).flatten()

    @staticmethod
    def matrix(data: Any) -> np.ndarray:
        return np.asarray(data)

    @staticmethod
    def zeros(shape: tuple[int, ...]) -> np.ndarray:
        return np.zeros(shape)

    @staticmethod
    def flatten(x: Any) -> np.ndarray:
        return np.asarray(x).flatten()

    @staticmethod
    def concatenate(arrays: list[np.ndarray], axis: int = 0) -> np.ndarray:
        return np.concatenate(arrays, axis=axis)


_NumpyMiniBackend.__abstractmethods__ = frozenset()


class _PassthroughIntegrator(Integrator[Any]):
    def apply_manifold_projection(self, x_next: Any) -> Any:
        return x_next

    def step(self, t: Any, x: Any, ode_fn: ContinuousODE[Any]) -> Any:
        return x


class _ParamDefaultsBlock(ConfiglessBlock[Any]):
    @classmethod
    def define(cls, config: BlockConfig) -> BlockDefinition:
        return (
            BlockDefinition()
            .declare_param("gain", dim=(1,), default=[2.5])
            .declare_param(
                "matrix",
                dim=(2, 2),
                default=[[1.0, 0.0], [0.0, 1.0]],
            )
        )


def test_build_p_uses_declared_param_defaults() -> None:
    system = System(_NumpyMiniBackend, name="default_param_test")  # type: ignore
    block = system.add_block(_ParamDefaultsBlock, "block")
    model = Compiler(
        CompilerSpec(integrator_cls=_PassthroughIntegrator, dt=0.01)
    ).compile(system)

    p = model.build_p()

    np.testing.assert_allclose(p, np.array([2.5, 1.0, 0.0, 0.0, 1.0]))
    assert model.param_defaults[block.params["gain"].path] == [2.5]


def test_build_p_overrides_only_provided_params() -> None:
    system = System(_NumpyMiniBackend, name="default_param_override_test")  # type: ignore
    block = system.add_block(_ParamDefaultsBlock, "block")
    model = Compiler(
        CompilerSpec(integrator_cls=_PassthroughIntegrator, dt=0.01)
    ).compile(system)

    p = model.build_p({block.params["gain"].path: np.array([4.0])})

    np.testing.assert_allclose(p, np.array([4.0, 1.0, 0.0, 0.0, 1.0]))
