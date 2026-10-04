"""
Tests for compiled parameter defaults using Signal-first API.
"""

from __future__ import annotations

from typing import Any

import fly_ruler_core as fr
import numpy as np
from fly_ruler_core.payloads import PAYLOADS


class _NumpyMiniBackend:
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


def _compile(ir: fr.PyIrBuilder) -> fr.CompiledModel[Any]:
    return fr.Compiler(fr.CompilerSpec(dt=0.01)).compile(ir, target=fr.targets.numpy)


@fr.block
def ParamDefaultsComp():
    fr.param("gain", default=np.array([2.5]))
    fr.param("matrix", default=np.array([[1.0, 0.0], [0.0, 1.0]]))


def test_build_p_uses_declared_param_defaults() -> None:
    @fr.system
    def Sys():
        ParamDefaultsComp("block")
        fr.export()

    ir = Sys.build("default_param_test")
    model = _compile(ir)

    p = model.p.build()
    np.testing.assert_allclose(p, np.array([2.5, 1.0, 0.0, 0.0, 1.0]))
    assert model.param_defaults["Root.block::gain"] == [2.5]


def test_build_p_overrides_only_provided_params() -> None:
    @fr.system
    def Sys():
        ParamDefaultsComp("block")
        fr.export()

    ir = Sys.build("default_param_override_test")
    model = _compile(ir)

    p = model.p.build({"Root.block::gain": np.array([4.0])})
    np.testing.assert_allclose(p, np.array([4.0, 1.0, 0.0, 0.0, 1.0]))


def test_large_param_default_is_externalized_but_builds_normally() -> None:
    @fr.block
    def LargeParam():
        fr.param("big", default=np.arange(2000.0), description="large default")

    @fr.system
    def Sys():
        LargeParam("block")
        fr.export()

    builder = Sys.build("Root")
    schema = PAYLOADS.for_json(builder._artifact_schema(include_exprs=False))
    default_value = schema["blocks"]["Root.block"]["params"]["big"]["default_value"]
    assert default_value["__flyruler_payload__"] == "external_array"
    assert default_value["size"] == 2000

    model = _compile(builder)
    p = model.p.default()
    np.testing.assert_allclose(p[:4], np.array([0.0, 1.0, 2.0, 3.0]))
    assert p.shape == (2000,)
