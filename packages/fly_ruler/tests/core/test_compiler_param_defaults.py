"""
Tests for compiled parameter defaults using Signal-first API.
"""

from __future__ import annotations

from typing import Any

import fly_ruler_core as core
import numpy as np
from fly_ruler_core import api as fr
from fly_ruler_core import runtime, targets
from fly_ruler_core.model.assets import _PAYLOADS
from fly_ruler_core.model.declaration import ModelDeclaration


def _compile(ir: ModelDeclaration) -> runtime.RuntimeInstance[Any]:
    return runtime.bind(
        core.compiler.compile(
            core.compiler.prepare(ir, settings=core.ModelSettings(dt=0.01)),
            target=targets.numpy,
        )
    )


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
    schema = _PAYLOADS.for_json(builder.ir._artifact_schema(include_exprs=False))
    default_value = schema["blocks"]["Root.block"]["params"]["big"]["default_value"]
    assert default_value["__flyruler_payload__"] == "external_array"
    assert default_value["size"] == 2000

    model = _compile(builder)
    p = model.p.default()
    np.testing.assert_allclose(p[:4], np.array([0.0, 1.0, 2.0, 3.0]))
    assert p.shape == (2000,)
