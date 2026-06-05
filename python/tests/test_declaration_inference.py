from __future__ import annotations

import fly_ruler_core as fr
import numpy as np
import pytest


def test_output_infers_signal_and_expression_metadata() -> None:
    @fr.block
    def Gain():
        u = fr.input("u", (3,), unit="N", description="input vector")
        fr.output("passthrough", u)
        fr.output("shifted", u + 1.0)
        fr.output("forced", u, dim=(2,), dtype="Bool")

    @fr.system
    def Sys():
        Gain(key="gain")
        return fr.outputs()

    schema = Sys(name="Root").to_schema_dict()
    outputs = schema["blocks"]["Root.gain"]["outputs"]

    assert outputs["passthrough"]["dim"] == [3]
    assert outputs["passthrough"]["dtype"] == "Float"
    assert outputs["shifted"]["dim"] == [3]
    assert outputs["forced"]["dim"] == [2]
    assert outputs["forced"]["dtype"] == "Bool"


def test_output_infers_constant_metadata() -> None:
    @fr.block
    def Constants():
        fr.output("scalar", 1.0)
        fr.output("vector", [1.0, 2.0, 3.0])
        fr.output("matrix", np.eye(2))
        fr.output("flag", True)
        fr.output("flags", [True, False])

    @fr.system
    def Sys():
        Constants(key="constants")
        return fr.outputs()

    outputs = Sys(name="Root").to_schema_dict()["blocks"]["Root.constants"]["outputs"]

    assert outputs["scalar"]["dim"] == [1]
    assert outputs["vector"]["dim"] == [3]
    assert outputs["matrix"]["dim"] == [2, 2]
    assert outputs["flag"]["dtype"] == "Bool"
    assert outputs["flags"]["dim"] == [2]
    assert outputs["flags"]["dtype"] == "Bool"


def test_param_infers_dimension_from_default() -> None:
    @fr.block
    def Params():
        fr.param("scalar", default=2.0)
        fr.param("vector", default=[1.0, 2.0, 3.0])
        fr.param("matrix", default=np.eye(2))
        fr.param("explicit", dim=(4,))

    @fr.system
    def Sys():
        Params(key="params")
        return fr.outputs()

    params = Sys(name="Root").to_schema_dict()["blocks"]["Root.params"]["params"]

    assert params["scalar"]["dim"] == [1]
    assert params["vector"]["dim"] == [3]
    assert params["matrix"]["dim"] == [2, 2]
    assert params["explicit"]["dim"] == [4]


def test_param_requires_dim_or_default() -> None:
    @fr.block
    def Bad():
        fr.param("missing")

    @fr.system
    def Sys():
        Bad(key="bad")
        return fr.outputs()

    with pytest.raises(TypeError, match="requires either dim or default"):
        Sys(name="Root")


def test_ragged_sequence_inference_errors() -> None:
    @fr.block
    def Bad():
        fr.output("ragged", [[1.0], [2.0, 3.0]])

    @fr.system
    def Sys():
        Bad(key="bad")
        return fr.outputs()

    with pytest.raises(TypeError, match="ragged"):
        Sys(name="Root")
